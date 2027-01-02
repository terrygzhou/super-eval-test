## Why

The superApp MCP server (`src/mcp_server.py`, 11 tools over stdio) shipped
before any guidance for agents outside this repo. An external agent had to
guess how to install the CLI, register the server, which tools exist, and
how to poll background jobs — or ask a human each time. EYWA-452 creates
one self-contained skill (`skills/superapp-mcp/SKILL.md`, delivered in
`0b8684e`) so an external agent can find, install, and use the tools on
its own, and a drift guard (`tests/test_superapp_skill.py`) so the skill
cannot silently go stale when the server changes.

## What Changes

- **One self-contained, triggerable skill.** Frontmatter trigger naming
  superApp / MCP / the covered jobs; install → register → discover →
  run → report order; copying the single file alone suffices
  (FR-1, FR-2, FR-3, AC-1.1, AC-2.1).
- **Registration for any MCP client.** Generic stdio `mcpServers`
  config, no-args `superApp-mcp` equivalent, absolute-path variant, and
  a Claude Code shortcut (FR-4, FR-5, AC-4.1, AC-5.1).
- **Tool reference + discovery.** Every tool (11 at baseline) with exact
  parameters, defaults, and return shapes; blocking vs background
  distinguished (FR-6, FR-7, AC-7.1, AC-7.2).
- **Six workflows.** Source-only analyze, analyze → generate, full
  pipeline, evaluation gate, agent mode, traces — with job polling,
  isolated outputs, and evidence reporting (FR-8–FR-12, AC-8.1, AC-9.1,
  AC-11.1, AC-12.1).
- **Safety, errors, CLI fallback.** Error table, ask-don't-guess and
  defaults rules, CLI-equivalence table (FR-13–FR-15).
- **Drift guard + README link.** AST parse of `src/mcp_server.py`
  asserts every tool/parameter is documented; JSON configs, sections,
  and the README link are tested (FR-16, FR-17, AC-16.1, AC-17.1).

## Capabilities

### New Capabilities

- `superapp-mcp-skill`: FR-1–FR-17 (US-1–US-6) — discoverability,
  install, registration, tool discovery/reference, six workflows, job
  polling, output isolation, evidence reporting, gate contract, error
  handling, safety defaults, CLI fallback, drift guard, README link.

### Modified Capabilities

- None: the MCP server, CLI, pipeline, and gate behaviour are unchanged.
  This change specifies and guards the skill that describes them.

## Impact

- **Behaviour**: none at runtime. Documentation + one test file.
- **Dependencies**: none new. The skill reuses the existing `superApp`
  entry points (`superApp mcp`, `superApp-mcp`).
- **Data**: none. Output-isolation guidance reuses
  `superApp_output/mcp-runs/` from the server.
- **Out of scope**: server/CLI changes, publishing beyond the repo
  (Q2), auto-generation, new workflows.
