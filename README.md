# SuperApp Test

**AI-driven E2E web application testing pipeline.** Analyzes source code, generates realistic test data, runs browser automation, and correlates results with server logs.

## Features

- **4-phase pipeline**: Source analysis → Data generation → Browser testing → Log correlation
- **Dual execution modes**:
  - `scripted` — Deterministic Playwright-based pipeline (default)
  - `agent` — OpenHands AI agent delegation (3-conversation workflow)
- **Source-aware test data**: Extracts form schemas, endpoints, and input validation rules from source code
- **Git-URL source**: `--source https://…` or `git@…` clones into `<output>/source/` automatically
- **LLM-powered generation**: Uses the LiteLLM proxy (default: `mistral-5-nano` via `localhost:4001`, authenticated with the `super-test` virtual key), with deterministic template fallback when the LLM is unreachable
- **Structured output**: JSON results with timestamps, test data, and server log correlation
- **Evaluation gate**: `superApp gate` runs a curated, versioned task suite (`tasks/`) through repeated deterministic trials, grades each trial, and regression-gates the result against a prior baseline using 95% Wilson confidence intervals — CI-native exit codes (0 pass / 1 regression / 2 infra) and JSON/Markdown/JUnit reports
- **Loop Engineering Factory integration**: SuperApp is the UAT node inside LEF's self-improving loop — LEF shells out to `superApp run` and the two systems share one OpenHands agent-server and LLM endpoint

## Quick Start

```bash
# Install (reinstall after pulling — the `superApp` entry point must resolve)
pip install -e .

# Run full pipeline
superApp run --target http://localhost:8081 --source /path/to/source

# Or run from a git URL (cloned into <output>/source/)
superApp run --target http://localhost:8081 --source https://github.com/org/app.git

# Dry run (analysis only)
superApp run --source /path/to/source --dry-run

# Source analysis only
superApp analyze --source /path/to/source

# Generate test data from existing schemas
superApp generate --schemas data/schemas.json

# Automated setup + run (sets env defaults, starts OpenHands, runs pipeline)
./run_test.sh

# Evaluation gate (task-suite trials + regression gating)
superApp gate --target http://localhost:8081            # establish a baseline
superApp gate --target http://localhost:8081 --baseline ./superApp_output/gate_report.json
```

## CLI Reference

```bash
# Main pipeline
superApp run \
  --target http://localhost:8081 \
  --source /path/to/source \
  --output ./superApp_output \
  --config config.yaml \
  --llm-url http://localhost:4001 \
  --llm-model mistral-5-nano \
  --variations 3 \
  --mode scripted \
  --agent-workspace /path/to/host/dir \
  --agent-timeout 600

# OpenHands container management
superApp openhands-start   # Start container on port 3005
superApp openhands-stop    # Stop container
superApp openhands-status  # Check status

# Evaluation gate (see "Evaluation Gate" below)
superApp gate --target http://localhost:8081 \
  --suite tasks \
  --n 7 \
  --baseline ./superApp_output/gate_report.json \
  --output ./superApp_output
```

| Option | Default | Notes |
|---|---|---|
| `--target` / `-t` | — | Required unless `--dry-run` |
| `--source` / `-s` | — | Local path **or** git URL; required |
| `--output` / `-o` | `./superApp_output` | Artifacts directory |
| `--config` / `-c` | none | Optional `config.yaml` |
| `--llm-url` / `--llm-model` | `http://localhost:4001` / `mistral-5-nano` | LiteLLM proxy (OpenAI-compatible); `super-test` virtual key by default |
| `--variations` / `-v` | 3 | Test data variations per form (1–5) |
| `--dry-run` | off | Analysis only |
| `--mode` | `scripted` | `scripted` \| `agent` |
| `--agent-workspace` | empty | Host dir mounted into the OpenHands container (agent mode) |
| `--agent-timeout` | 600 | Agent timeout in seconds |

`superApp gate` options:

| Option | Default | Notes |
|---|---|---|
| `--target` / `-t` | — | URL of the target webapp to gate against |
| `--source` / `-s` | — | Local path or git URL (optional; the gate uses the task suite, not the analyzer) |
| `--suite` | `tasks` | Directory of task YAML files |
| `--n` | 7 | Trials per task (enforced 5–10) |
| `--baseline` | none | Prior `gate_report.json` to compare against; omit to establish a baseline |
| `--fail-on-regression/--no-fail-on-regression` | on | Exit 1 when a significant regression vs. baseline is detected |
| `--cost-gate` | off | Treat a cost-limit breach as a gate failure |
| `--output` / `-o` | `./superApp_output` | Report directory (`gate_report.{json,md,xml}`, `cost.json`) |
| `--config` / `-c` | none | Optional `config.yaml` (defaults to self-contained) |
| `--llm-url` / `--llm-model` | `http://localhost:4001` / `mistral-5-nano` | LiteLLM proxy; used only by an optional LLM-judge grader |

## MCP

`superApp` is CLI-only, but an agent can use it via a thin CLI-backed MCP
server (stdio). Launch it with `superApp mcp` or the `superApp-mcp` console
script; the server (`src/mcp_server.py`) shells out to the CLI commands and
returns their JSON outputs.

**External agents:** use the ready-made skill at
[`skills/superapp-mcp/SKILL.md`](skills/superapp-mcp/SKILL.md) — it walks
an agent through finding/installing the CLI, registering the server, and
calling every tool below (workflows, job polling, error handling, and CLI
equivalents). Copy that single file into your client's skills directory.

Generic client config example:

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

### Tools

| Tool | Description |
|---|---|
| `analyze` | Run source analysis only: extract form schemas, routes, and validators from `--source`. |
| `generate` | Generate test data from existing schemas (e.g. `data/schemas.json`). |
| `run_pipeline_start` | Start the full pipeline (`superApp run`) as a background job and return its job id. |
| `gate_start` | Start the evaluation gate (`superApp gate`) as a background job and return its job id. |
| `job_status` | Check the status of a job started with `run_pipeline_start` or `gate_start`. |
| `job_result` | Fetch the JSON result/output of a completed job. |
| `traces_query` | Query stored run traces / results. |
| `traces_prune` | Prune old stored traces / results. |
| `openhands_status` | Check whether the OpenHands agent-server container is running and healthy. |
| `openhands_start` | Start the OpenHands agent-server container. |
| `openhands_stop` | Stop the OpenHands agent-server container. |

Long runs use the start/status/result job pattern: start a pipeline or gate
run, poll it with `job_status`, then fetch the outcome with `job_result`.
Each call gets its own output dir under `superApp_output/mcp-runs/` unless an
output dir is specified explicitly.

## Architecture

```mermaid
graph LR
    subgraph CLI["CLI Layer"]
        USER[("User")]
        CLI_CLI["cli.py<br/>Typer CLI"]
    end

    subgraph CORE["Core Pipeline"]
        PIPE["pipeline.py<br/>Orchestrator<br/>(scripted | agent)"]
    end

    subgraph SCRIPTED["Scripted Mode"]
        P1["P1: source_analyzer.py<br/>Form/Route Extraction"]
        P2["P2: data_generator.py<br/>LLM Test Data Gen"]
        P3["P3: test_runner.py<br/>Playwright E2E"]
        P4["P4: log_monitor.py<br/>Log Correlation"]
    end

    subgraph AGENT["Agent Mode"]
        OH_CLI["openhands_client.py<br/>REST Client"]
        OH_SRV["OpenHands Agent Server<br/>(Docker :3005)"]
        CONV["3 Conversations<br/>1. Analyze → schemas<br/>2. Test → results<br/>3. Report → JSON/MD"]
    end

    subgraph GATE["Evaluation Gate (superApp gate)"]
        SUITE["task_suite.py<br/>Load/validate tasks/*.yaml"]
        GRADERS["graders.py<br/>Scripted + LLM-judge grading"]
        STAT["stat_gate.py<br/>Wilson CI + baseline compare"]
        COST["cost_tracker.py<br/>Cost / latency capture"]
    end

    subgraph EXT["External Systems"]
        LLM["LLM Endpoint<br/>(vLLM / OpenAI)"]
        BROWSER["Playwright<br/>Chromium"]
        TARGET["Target Web App"]
        LOGS["Server Logs<br/>(Docker / file / journalctl)"]
    end

    USER -->|"superApp run"| CLI_CLI
    CLI_CLI -->|"delegates"| PIPE

    USER -->|"superApp gate"| CLI_CLI
    CLI_CLI -->|"gate"| SUITE
    SUITE -->|"N trials / task"| P3
    P3 -->|"trials"| GRADERS
    GRADERS -->|"pass rates"| STAT
    GRADERS -->|"tokens / latency"| COST
    STAT -->|"gate_report.{json,md,xml}"| USER
    COST -->|"cost.json"| USER

    PIPE -->|"mode=scripted"| P1
    P1 --> P2
    P2 --> P3
    P3 --> P4

    PIPE -->|"mode=agent"| OH_CLI
    OH_CLI -->|"REST API"| OH_SRV
    OH_SRV --> CONV

    P1 -->|"reads source"| TARGET
    P2 -->|"schema → test data"| LLM
    P3 -->|"headless browser"| BROWSER
    P3 -->|"navigate/fill/submit"| TARGET
    P4 -->|"error patterns"| LOGS

    OH_SRV -->|"sandbox testing"| TARGET
    CONV -->|"test data gen"| LLM
```

Higher-level scenario views (standalone pipeline and LEF × SuperApp integration) live in [`docs/diagrams/`](docs/diagrams/):
- `superapp-standalone.mmd` / `.svg` — the 4-stage pipeline, Mermaid-rendered
- `lef-superapp-integrated.mmd` / `.svg` — the LEF loop with SuperApp as UAT node
- `*.workflow.json` / `.html` — interactive Archify versions of the same two diagrams

### Scripted Mode

Runs the 4-phase pipeline deterministically:
1. **Analyze** — Scans source code for forms, routes, and input schemas
2. **Generate** — Creates N test data variations per form via LLM (template fallback when the LLM is down)
3. **Test** — Executes Playwright browser tests with generated data
4. **Correlate** — Matches server logs to test results by time window

### Agent Mode
Delegates to OpenHands Agent Server via 3 sequential conversations sharing one workspace:
1. **Analyze** — AI examines source code and generates schemas + test data
2. **Test** — AI writes and runs Playwright tests
3. **Report** — AI compiles structured results

### Evaluation Gate

`superApp gate` is a regression-gating layer on top of the deterministic
scripted runner (`test_runner` + `log_monitor`; no LLM data generation, no
OpenHands). Design: [`openspec/changes/add-eval-gate/`](openspec/changes/add-eval-gate/)
(`design.md`, `proposal.md`, `specs/`).

- **Input** — a curated, versioned task suite in [`tasks/`](tasks/) (`*.yaml`).
  Each task is *data, not code*: a fixed form + fixed inputs, with optional
  graders and cost limits. Tasks never generate their own inputs, so gate runs
  stay comparable across model/prompt changes. Loaded/validated by
  `src/task_suite.py`.
- **Trials** — each task runs N trials (default 7, enforced 5–10) through the
  deterministic runner. Every trial is graded by `src/graders.py`: a
  deterministic `ScriptedGrader` (runner steps + error indicators) or an
  optional `LlmJudgeGrader` on a separate judge endpoint.
- **Statistics** — `src/stat_gate.py` computes per-task success rates with 95%
  Wilson confidence intervals and only flags a regression when the interval
  does *not* overlap the baseline's — single-run noise doesn't fail the gate.
- **Cost** — `src/cost_tracker.py` records per-task tokens, LLM calls,
  wall-clock latency, and estimated USD cost (from a configurable rate table).
- **Exit codes** — `0` pass / baseline established, `1` regression (or cost
  breach with `--cost-gate`), `2` infra error (missing/empty suite, runner
  failure). Pass `--baseline <prior gate_report.json>` to compare; omit it to
  establish a baseline.
- **Outputs** (under `--output`, default `./superApp_output`):
  `gate_report.json` (machine-readable, reusable as the next `--baseline`),
  `gate_report.md` (human-readable), `gate_report.xml` (JUnit), and
  `cost.json`.

## Loop Engineering Factory Integration

SuperApp is the **UAT node** in the LEF self-improving loop (LangGraph: `DISCOVER → DEFINE → PLAN → ARCH_REVIEW → BUILD → SEED_DATA → VERIFY → SHIP → REFLECT`).

```
LEF cycle:
  DISCOVER → … → BUILD (OpenHands) → SEED_DATA → VERIFY ─┐
      ↑                                                    │
      └──────── REFLECT ←── SHIP ←────────────────────────┘
                                    │
                                    └─ superApp run (subprocess)
                                       agent mode → shared OpenHands container
```

Key integration points:

- **Subprocess call** — LEF's `VERIFY` node shells out to `superApp run …`; the `superApp` command name is part of the public contract (rename it and LEF breaks). LEF reads its own `superApp:` config key and passes `superApp_mode` (`scripted` \| `agent`) through its graph state.
- **Shared OpenHands agent-server** — LEF's BUILD subgraph and SuperApp's agent mode both delegate to the *same* `openhands-server` container on `loop_factory_loop_factory_network`, so builds and UAT runs share one agent workspace.
- **Shared LLM** — both systems pin to `mistral-5-nano` via the LiteLLM proxy on `:4001` (host-gateway path from Docker).
- **Feedback loop** — SuperApp verdicts feed LEF's `REFLECT` node (`FeedbackAggregator` + `diff_engine`), which proposes config diffs — including the `superApp:` key — applied through a HIL gate on the next cycle.

See [`docs/diagrams/lef-superapp-integrated.svg`](docs/diagrams/lef-superapp-integrated.svg) for the full topology.

## Output

```
superApp_output/
├── data/
│   ├── schemas.json          # Extracted form schemas
│   ├── test_data.json        # Generated test data
│   └── test_results.json     # Browser test results
├── logs/
│   └── correlation_report.json  # Log correlation analysis
├── artifacts/              # Screenshots, DOM snapshots
├── agent_report.json       # Agent mode final report
├── gate_report.json        # superApp gate: machine-readable verdict (next --baseline)
├── gate_report.md          # superApp gate: human-readable report
├── gate_report.xml         # superApp gate: JUnit report
└── cost.json               # superApp gate: per-task cost / latency
```

## Tests

The test suite lives in [`tests/`](tests/) (57 tests: CLI gate, cost tracker,
graders, pipeline gate, statistical gate, task suite, and fixes). Install the
dev extras and run:

```bash
pip install -e .[dev]   # pytest + pytest-asyncio
pytest
```

## Requirements

### All Modes
- **Python 3.12+**
- **LLM endpoint** (OpenAI-compatible API). Default: `mistral-5-nano` via LiteLLM on `http://localhost:4001` (virtual key `super-test`). Must be reachable from your host machine.

### Scripted Mode Only
- **Playwright** browsers: `playwright install`

### Agent Mode — OpenHands Container

Agent mode requires the **OpenHands Agent Server** container. It is managed via `compose.yaml` in this repo and spawns ephemeral sandbox containers inside the OpenHands runtime.

#### Prerequisites

| Requirement | Notes |
|---|---|
| Docker & Docker Compose v2 | Container runtime + compose orchestration |
| Docker-in-Docker | OpenHands mounts `/var/run/docker.sock` to spawn sandbox containers |
| Accessible LLM | `LLM_BASE_URL` + `LLM_MODEL` env vars on the container (default: `mistral-5-nano` via LiteLLM on host-gateway `:4001`) |
| `loop_factory_loop_factory_network` | External Docker network; the container joins it so it shares an agent-server with LEF's BUILD subgraph |

#### Quick Setup

```bash
# 1. LLM endpoint is configured in compose.yaml environment vars:
#    - LLM_BASE_URL=http://host.docker.internal:4001
#    - LLM_MODEL=mistral-5-nano
#
# 2. Start the OpenHands container:
docker compose -f compose.yaml up -d
#
# 3. Verify it is healthy:
curl -s http://localhost:3005/health
# → {"status":"ok"}
#
# 4. Run the pipeline in agent mode:
python3 -m src.cli run --target http://host.docker.internal:8081 \
  --source /path/to/source --output ./superApp_test \
  --mode agent --agent-timeout 3600
#
# 5. Stop when done (optional — pipeline auto-stops):
docker compose -f compose.yaml down
```

#### How It Works

The `compose.yaml` mounts:
- `~/.openhands` → persistent agent data (SQLite, sessions)
- `./workspace/` → source code workspace (mounted as `/opt/workspace_base` inside the container)
- `/var/run/docker.sock` → Docker socket for sandbox container spawning

The `extra_hosts` entry (`host.docker.internal:host-gateway`) allows the OpenHands container to reach the target application running on your host machine. **Use `http://host.docker.internal:<port>` as your `--target` URL** so the agent can reach it from inside the sandbox.

#### Supported OpenHands Versions

Tested with **OpenHands Agent Server v1.30.0**. Newer versions may require payload alignment in `src/openhands_client.py`. The agent uses these tool names: `terminal`, `file_editor`, `write_file`, `read_file`, `edit`, `glob`, `grep`, `list_directory`.

#### Troubleshooting

| Symptom | Fix |
|---|---|
| `Connection refused` on `http://localhost:3005` | Container not running. Run `docker compose -f compose.yaml up -d`. |
| Agent finishes with 0 actions | LLM not reachable from inside the container. Verify `LLM_BASE_URL` env var points to an IP reachable from Docker (e.g., host-gateway). |
| `PermissionError` on workspace cleanup | Root-owned artifacts from a crashed prior run. Run `sudo rm -rf workspace/source workspace/artifacts`. |
| Agent can't reach target URL | Target URL resolves to IPv6 or loopback from inside the container. Use `http://host.docker.internal:<port>`. |

## Config (Optional)

Create `config.yaml` for persistent settings (see [`config.example.yaml`](config.example.yaml)):

```yaml
target:
  url: "http://localhost:8081"
  scan_paths: ["/", "/login", "/register"]

source:
  root: "/path/to/source"
  form_patterns: ["**/forms.py", "**/schemas.py", "**/models.py"]
  route_patterns: ["**/routes.py", "**/api.py"]

llm:
  base_url: "http://localhost:4001"
  model: "mistral-5-nano"

browser:
  headless: true
  timeout_ms: 30000
  viewport:
    width: 1280
    height: 720

logs:
  type: "docker"            # docker | file | journalctl
  docker_container: "myapp"
  error_patterns:
    - "ERROR"
    - "Exception"
    - "Traceback"

pipeline:
  data_variations: 3
  max_pages: 3
```

## Repository Layout

```
src/                  CLI + pipeline modules (Typer app `superApp`)
  cli.py              Typer CLI: run, analyze, generate, gate, openhands-start/stop/status
  pipeline.py         Pipeline orchestrator (scripted | agent modes) + run_gate()
  task_suite.py       Evaluation gate: load/validate tasks/*.yaml
  graders.py          Evaluation gate: scripted + LLM-judge trial graders
  stat_gate.py        Evaluation gate: Wilson CI + baseline regression compare
  cost_tracker.py     Evaluation gate: per-task cost / latency capture
tasks/                Curated gate task suite (YAML: fixed inputs + graders/cost limits)
tests/                pytest suite (57 tests)
openspec/changes/     Design docs — add-eval-gate/ (gate proposal, design, specs, tasks)
compose.yaml          OpenHands agent-server container
run_test.sh           Automated setup & run script (SUPERAPP_* env overrides)
config.example.yaml   Configuration template
tools/mermaid-cli/    Local pnpm install of @mermaid-js/mermaid-cli
                      (used to render docs/diagrams/*.mmd → .svg)
docs/diagrams/        Architecture diagrams (Mermaid .mmd/.svg + Archify .json/.html)
report/               Test reports (gitignored)
```

## License

MIT
