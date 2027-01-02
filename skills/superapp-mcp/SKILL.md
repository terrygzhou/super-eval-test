---
name: superapp-mcp
description: >-
  Use the superApp MCP server to test a web app from any agent client:
  discover and install the superApp CLI, register the stdio MCP server,
  analyze source for form schemas, generate realistic test data, run the
  full Playwright E2E pipeline, run the evaluation gate, query traces, and
  manage the OpenHands agent-server container. Use when the user asks to
  test, gate, or evaluate a web app with superApp, super-eval-test, MCP,
  Playwright E2E, form schemas, test-data generation, or an evaluation
  gate, or when an external agent needs to find, install, or use the
  superApp tools. Do not use for writing app code, unit tests, or API-only
  tests with no browser forms.
---

# superApp MCP — test a web app with the 11 MCP tools

superApp is a CLI-backed MCP server (stdio). Every tool shells out to the
`superApp` CLI and returns its JSON artifacts, so the MCP server is a thin
adapter over one contract. There is no separate server to host: install the
CLI once, register it with your MCP client, then call the tools below.

Work in this order: **Install → Register → Discover → Run a workflow →
Report from the returned evidence.** Do not invent a target URL, source
path, or form field — ask the user, or discover it first with `analyze`.

## 1. Install

Python 3.12+ is required. Install into a venv so the absolute path you
register later is stable.

```bash
git clone https://github.com/terrygzhou/super-eval-test
cd super-eval-test
python3 -m venv .venv
.venv/bin/pip install -e .
which superApp            # must print a path; reinstall with pip install -e . after any pull
superApp --help           # lists run, analyze, generate, gate, mcp, traces, openhands-*
```

Only install extras when the workflow needs them:

- `playwright install` — only for a full (non-`dry_run`) pipeline run.
- Docker + `docker compose` — only for agent mode (`openhands_*` tools).

If `superApp` is not on `PATH`, the server falls back to
`python -m src.cli`, which only works when launched from the repo root.
Prefer an installed `superApp` (or the venv absolute path, §2) so the
client can be launched from anywhere.

## 2. Register the MCP server

Register the server under the name `superApp`, stdio transport, and
**restart the client** after editing the config — most clients only read
it at startup.

Generic config (`mcpServers` JSON — Claude Code, Cursor, and most MCP
clients accept this shape; see each client's docs for its file location):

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

Equivalent entry point with no args — use it if your client prefers the
console script:

```json
{
  "mcpServers": {
    "superApp": {
      "command": "superApp-mcp",
      "args": []
    }
  }
}
```

If `superApp` is not on `PATH`, use the venv absolute path from §1
(the repo's own `.mcp.json` does this):

```json
{
  "mcpServers": {
    "superApp": {
      "command": "/home/terry/projects/super-eval-test/.venv/bin/superApp",
      "args": ["mcp"]
    }
  }
}
```

Claude Code shortcut:

```bash
claude mcp add superApp -- superApp mcp
```

Copying this skill anywhere: it is a single self-contained file — copy
`skills/superapp-mcp/SKILL.md` (this file) into your client's skills
directory, e.g. `~/.claude/skills/superapp-mcp/SKILL.md`, or point the
agent at the repo URL above. No other files are needed.

## 3. Discover the tools

1. If your client supports tool listing, list the tools and confirm the
   server named `superApp` exposes exactly the 11 tools in §4. A missing
   server or a stale list means the config in §2 was not reloaded.
2. If listing is unavailable, use the table in §4 — it is the contract.
   Tool names and parameter names are exact; do not guess or rename them.
3. Confirm prerequisites for the chosen workflow before calling anything
   (target reachable, source path or git URL present, Docker for agent
   mode). See the workflow in §5.

## 4. Tool reference

All tools return a JSON object. `exit_code` is present on blocking tools;
`output` is the run's directory. Jobs started by the `*_start` tools are
kept **in memory by the server process** — poll them with the same
`job_id`, in the same server session, before the server restarts.

### Blocking tools (return immediately)

| Tool | Purpose | Parameters | Returns / notes |
|---|---|---|---|
| `analyze` | Phase 1 only: extract form schemas, routes, validators from source. | `source` (required: local path or git URL), `output` (optional; omit for an isolated dir) | `exit_code`, `stdout_tail`, `schemas` (parsed `data/schemas.json`, or `null`), `output`. If `schemas` is `null`, read `stdout_tail` before retrying. |
| `generate` | Phase 2 only: generate test data from an existing `schemas.json`. | `schemas` (required: **path** to `schemas.json`, e.g. the `output/data/schemas.json` returned by `analyze`), `output` (optional), `llm_url`, `llm_model`, `llm_api_key` (optional; omit to use defaults), `variations` (default `3`) | `exit_code`, `stdout_tail`, `test_data` (parsed `data/test_data.json`, or `null`), `output`. Never pass inline JSON for `schemas` — pass a file path. |
| `job_status` | Poll a job started by `run_pipeline_start` or `gate_start`. | `job_id` (required, exactly as returned) | Job record: `status` (`running` / `done` / `error`), `exit_code`, `stdout_tail`, `started`, `finished`, `argv`, `output` — or `{"error": "unknown job_id"}`. |
| `job_result` | Fetch a finished job's record plus parsed reports. | `job_id` (required) | Job record, plus `gate_report` when `gate_report.json` exists and `correlation_report` when `logs/correlation_report.json` exists. |
| `traces_query` | Query stored trial traces for a task. | `task` (required), `since`, `until` (optional, RFC3339), `run_id`, `endpoint` (optional) | `exit_code` and `rows` (list) on success, or `exit_code` and `error`. Empty `rows` is a valid answer, not a failure. |
| `traces_prune` | Delete traces older than a retention period. | `retention_days` (default `90`), `endpoint` (optional) | `exit_code` plus the parsed result (e.g. `deleted`, `retention_days`). |
| `openhands_status` | Check whether the OpenHands agent-server container is up. | none | `exit_code`, `stdout_tail`. |
| `openhands_start` | Start the OpenHands container (`docker compose up -d`). | none | `exit_code`, `stdout_tail`. |
| `openhands_stop` | Stop the OpenHands container. | none | `exit_code`, `stdout_tail`. |

### Background tools (return a `job_id` immediately)

| Tool | Purpose | Parameters | Returns / notes |
|---|---|---|---|
| `run_pipeline_start` | Full pipeline: analyze → generate → Playwright run → log correlation. | `target` (required: webapp URL), `source` (required: local path or git URL), `output` (optional), `mode` (`scripted` default, or `agent`), `variations` (default `3`), `dry_run` (`true` = analysis only; `target` is still required by the tool), `llm_url`, `llm_model` (optional) | `{"job_id": ..., "output": ...}` only. Poll with `job_status`, then read `job_result`. |
| `gate_start` | Evaluation gate: deterministic task-suite trials + regression compare vs. a baseline. | `target` (required), `output` (optional), `suite` (default `tasks` — run from the repo root or pass an explicit dir), `n` (default `7`, enforced 5–10), `baseline` (optional path to a prior `gate_report.json`; omit to establish one), `cost_gate` (default `false`), `fail_on_regression` (default `true`) | `{"job_id": ..., "output": ...}` only. Exit codes: `0` pass, `1` regression, `2` infra error. |

## 5. Workflows

### W1 — Source only: what forms does this app have?

Prerequisites: a local source path or git URL for the app (ask the user
if not given). No target URL, browser, or Docker needed.

Use `analyze` alone. Do not start a browser or a job.

1. `analyze(source="<local path or git URL>")`.
2. If `exit_code != 0` or `schemas` is `null`, report `stdout_tail` and
   check the source path/URL first — do not invent forms or fields.
3. Report only what `schemas` contains (form names, fields, routes).

### W2 — Analyze, then generate test data

Prerequisites: a local source path or git URL (as in W1). LLM settings
stay at their defaults unless the user supplied values.

1. `analyze(source=...)` and keep the returned `output`.
2. `generate(schemas="<output>/data/schemas.json")` — the path, not the
   content. Omit `llm_url` / `llm_model` / `llm_api_key` unless the user
   gave explicit values; keep `variations` at `3` unless asked otherwise.
3. Report from `test_data`; if it is `null`, report `stdout_tail`.

### W3 — Full end-to-end run (scripted, default)

Prerequisites: target URL reachable from this machine, `playwright
install` done, source available.

1. `run_pipeline_start(target="<URL>", source="<path or git URL>")`.
2. Poll with `job_status(job_id=...)` every ~15–30 s until `status` is
   `done` or `error`. Do not busy-poll, do not guess a `job_id`, and do
   not start a second job while the first is running.
3. `job_result(job_id=...)` and inspect `correlation_report` (and
   `stdout_tail` / `exit_code` if it is absent). Judge pass/fail from the
   correlation report, not from `stdout_tail` alone.
4. Report the `job_id`, `output` dir, `exit_code`, and the correlation
   evidence. If `status` is `error` or the report is missing, say what
   `stdout_tail` shows — do not claim success.

### W4 — Evaluation gate (establish, then regression-check)

Prerequisites: a target URL reachable from this machine, run from the
repo root (for the default `tasks/` suite) or an explicit `suite` dir.

1. First run, no baseline: `gate_start(target="<URL>")` → poll → `job_result`.
   Save the returned `output` — its `gate_report.json` is the baseline.
2. Later runs: `gate_start(target="<URL>", baseline="<first run output>/gate_report.json")`.
3. Interpret `job_result`'s `gate_report` and `exit_code`: `0` pass,
   `1` regression vs. baseline, `2` infra error (check `stdout_tail`
   first — usually the suite dir or the target).
4. Use `n` only within 5–10; `cost_gate` only when the user wants cost
   limits to gate the result.

### W5 — Agent mode (OpenHands)

Prerequisites: Docker + `docker compose` available, a reachable target
URL and source (as in W3), and an LLM reachable from inside the
container (e.g. `host.docker.internal`).

Only when the user asks for agent mode.

1. `openhands_status()`. If not running, `openhands_start()` and poll
   `openhands_status()` until it reports up.
2. `run_pipeline_start(target=..., source=..., mode="agent")`, then poll
   and fetch the result exactly as in W3.
3. If the agent made 0 actions, the LLM is probably unreachable from
   inside the container — check the LLM URL (it must be reachable from
   Docker, e.g. `host.docker.internal`, not a bare hostname). Do not
   restart the pipeline in a loop without changing something.

### W6 — Traces (read first, prune only on request)

Prerequisites: a task name from the user; stored traces exist only
where a gate run has written them.

1. `traces_query(task="<task name>")` with `since` / `until` (RFC3339)
   and `run_id` only when the user supplied them.
2. `traces_prune()` only when explicitly asked; default retention is 90
   days. Report `deleted` from the result.

## 6. Output and isolation rules

- Omit `output` unless you need a stable path: each call then gets its
  own `superApp_output/mcp-runs/<tool>-<id>` directory, so concurrent
  calls never clobber each other. Never reuse one `output` for two
  concurrent calls.
- Pass an explicit `output` when the next step depends on the first:
  `analyze` → `generate` (§W2), or when saving a gate baseline (§W4).
- Launching the server from the repo root matters for the
  `python -m src.cli` fallback and for the default `tasks/` suite.
  Prefer an installed `superApp` on `PATH` (§1–§2) and pass explicit
  `suite` / `output` paths when in doubt.

## 7. Error handling

| Symptom | Likely cause | Next step |
|---|---|---|
| `schemas` / `test_data` is `null` | CLI failed, or no schemas file written | Read `stdout_tail`; fix `source` / `schemas` path; retry once. |
| `{"error": "unknown job_id"}` | Wrong id, or the server restarted | Use the exact `job_id` from the `*_start` return; restart the run if the server restarted. |
| Job stuck in `running` | Long Playwright / LLM run | Keep polling; do not duplicate the job. Report the `job_id` if you must stop. |
| Gate `exit_code` 2 | Infra: suite dir or target unreachable | Check `stdout_tail` and the `suite` dir before retrying. |
| `openhands_*` fails | Docker not running / compose file missing | Confirm Docker, then retry `openhands_status` before starting again. |

## 8. Safety and reporting

- Ask for `target` and `source` when the user did not give them. Never
  guess URLs, ports, or field names.
- Leave `llm_url`, `llm_model`, `llm_api_key` at their defaults unless
  the user supplied values; do not paste keys into comments or reports.
- `openhands_start` / `openhands_stop` and `traces_prune` change state
  outside the run — call them only when the workflow calls for it.
- Report evidence, not impressions: tool called, `job_id` / `output`,
  `exit_code`, and the specific field or report that supports the
  conclusion. If a step was blocked, name the blocker.

## Quick reference — no MCP client? Use the CLI equivalents

| MCP tool | CLI |
|---|---|
| `analyze` | `superApp analyze --source <path-or-URL> --output <dir>` |
| `generate` | `superApp generate --schemas <schemas.json> --output <dir>` |
| `run_pipeline_start` | `superApp run --target <URL> --source <path-or-URL>` (blocking) |
| `gate_start` | `superApp gate --target <URL>` (blocking) |
| `traces_query` / `traces_prune` | `superApp traces query --task <name>` / `superApp traces prune` |
| `openhands_*` | `superApp openhands-status` / `openhands-start` / `openhands-stop` |
