# EYWA-452 — SRS: Skill for external agents to discover, install, and use the superApp MCP tools

**Phase:** A — SRS (WHAT, technology-agnostic). No file layout, test
mechanics, or section-by-section wording here; those are Phase B.
**Derives from:** OpenSpec change `openspec/changes/eywa-452-superapp-mcp-skill/`
(`proposal.md` + `specs/superapp-mcp-skill/spec.md`) — identical US/FR/AC IDs.
**Sources (read):** issue EYWA-452; `src/mcp_server.py` (11 `@mcp.tool()`
definitions, grounded by AST in `tests/test_superapp_skill.py`);
`skills/superapp-mcp/SKILL.md` at starting commit `0b8684e`; `src/cli.py`
(`mcp`, `openhands-*`), `pyproject.toml` (`superApp-mcp` entry point);
`README.md` MCP section; prior SRS format `docs/sdlc/EYWA-421-srs.md`.
**Baseline note:** the skill was delivered ahead of this spec in commit
`0b8684e` (`docs: add superapp-mcp skill for external agents`) — this SRS
specifies that delivered artifact so Terry's approval validates what exists;
Phase B verifies it and changes it only where approval says so. If approval
changes a requirement, the skill — not the SRS — is reworked.
**Counts:** 6 user stories · 17 functional requirements (all Must) ·
41 acceptance criteria. Every FR traces to a US; every US has ≥1 FR.

## 1. Purpose, scope, stakeholders

**Purpose.** An agent that has never seen superApp — in any MCP client,
on any machine — should be able to find the skill, install the tools it
describes, register them with its client, discover exactly which tools
exist, and then run the right workflow (analyze, generate, full pipeline,
evaluation gate, agent mode, or traces) and report evidence — following
only the skill, with no human narrating the steps. The skill is the
onboarding contract between the repo and the outside world; if it drifts
from the server, agents call tools that do not exist.

**Scope.** The skill document and its truthfulness guard only. The MCP
server itself (`src/mcp_server.py`), the CLI, the pipeline, the gate, and
the OpenHands container are already built and are *described* here, not
re-specified. Publishing the skill beyond this repo is an open question
(Q2), not a requirement yet.

**Stakeholders.** Terry (approver — the only gate to Phase B; decides
Q1–Q4 below); external agent (primary user — discovers, installs, runs);
human user of that agent (supplies target/source, reads the evidence
report); maintainer / Chief Engineer (keeps the skill in sync when the
server changes); QA Engineer (AC coverage); LEF (secondary consumer of
the same tools, unchanged).

## 2. User stories

### US-1: External agent discovers and installs on its own

**Story:** As an external agent with no prior superApp knowledge, I want
the skill to be findable by trigger and to walk me from a fresh machine
to a working install, so that I can start using the tools without a
human narrating the setup.

**Priority:** Must

**Independent test:** Give a fresh agent only the skill; following it
alone reaches a verified install (entry point runs) without inventing
any path, key, or version.

**Functional requirements:** FR-1 (US-1), FR-2 (US-1), FR-3 (US-1)

**Acceptance scenarios**

1. **Scenario:** Single self-contained skill is findable and portable
   - Given an agent client that loads skills by trigger description
   - When it sees a task about testing a web app with superApp / MCP
   - Then the skill triggers, and copying that one file alone is enough
     to use it — no companion files are needed

2. **Scenario:** Fresh install from the skill alone
   - Given no superApp installed and only the skill's install steps
   - When the agent follows them in order
   - Then the install is verified (the entry point runs) before any
     registration is attempted

3. **Scenario:** Optional dependencies only when needed
   - Given a source-only analysis workflow
   - When the agent installs
   - Then browser-automation and container prerequisites are not
     installed up front — only the ones the chosen workflow needs

**Acceptance criteria:** AC-1.1, AC-1.2, AC-2.1, AC-2.2, AC-2.3, AC-3.1

**Out of scope:** Where the skill is hosted beyond the repo (Q2); a
one-command installer (Phase B may add one, not required here).

---

### US-2: Agent registers the server in its own client

**Story:** As an external agent, I want registration guidance that works
in a generic MCP client and in the common shortcut case, so that the
server appears under a stable name without me guessing config shapes.

**Priority:** Must

**Independent test:** In a fresh client config, applying only the
skill's registration block (then restarting the client) makes the
server listable under its agreed name.

**Functional requirements:** FR-4 (US-2), FR-5 (US-2)

**Acceptance scenarios**

1. **Scenario:** Generic client registration
   - Given an MCP client that reads the standard server map
   - When the agent adds the documented block
   - Then the server is registered by name over stdio with the right
     command and arguments, and the client is restarted to pick it up

2. **Scenario:** Entry point not on PATH
   - Given the installed command is not on the client's PATH
   - When the agent registers with the absolute-path variant
   - Then the same server is launched, from any working directory

3. **Scenario:** Shortcut client
   - Given a Claude Code client
   - When the agent uses the documented shortcut
   - Then the server is added without hand-editing config, and the
     skill defers config-file locations to the client's own docs

**Acceptance criteria:** AC-4.1, AC-4.2, AC-4.3, AC-4.4, AC-5.1, AC-5.2

**Out of scope:** Every client's config file location and syntax
differences — the skill names the generic shape and the shortcut only.

---

### US-3: Agent discovers the tools and picks the workflow

**Story:** As an external agent, I want to discover the exact tool set
and read a complete reference before calling anything, so that I call
real tools with real parameter names and defaults, never guessed ones.

**Priority:** Must

**Independent test:** With only the skill, an agent lists the tools,
matches them against the reference, and names the correct workflow for
"analyze this source only" without calling a browser or a job.

**Functional requirements:** FR-6 (US-3), FR-7 (US-3)

**Acceptance scenarios**

1. **Scenario:** Tool listing confirms the reference
   - Given a registered, restarted client
   - When the agent lists the tools
   - Then the exposed set matches the skill's reference exactly, and a
     mismatch is treated as a stale registration, not a new tool

2. **Scenario:** Listing unavailable
   - Given the client has no tool-listing capability
   - When the agent needs the contract
   - Then the documented reference table is the contract to follow

3. **Scenario:** Exact names and defaults
   - Given the reference for a tool
   - When the agent calls it
   - Then parameter names, required/optional status, and defaults are
     exactly as documented — nothing renamed, nothing invented

**Acceptance criteria:** AC-6.1, AC-6.2, AC-6.3, AC-7.1, AC-7.2, AC-7.3

**Out of scope:** Adding or renaming tools (server change — the drift
guard in US-6 forces the skill to follow, never the reverse).

---

### US-4: Agent runs workflows correctly and reports evidence

**Story:** As an external agent, I want step-by-step workflows for the
six jobs the tools support, with polling, isolation, and evidence
rules, so that a run I report as done is actually done, from returned
evidence — not from a guess.

**Priority:** Must

**Independent test:** For each of the six workflows, run it following
only the skill against a reachable target/source and confirm the
reported conclusion matches the returned report or exit code.

**Functional requirements:** FR-8 (US-4), FR-9 (US-4), FR-10 (US-4),
FR-11 (US-4), FR-12 (US-4)

**Acceptance scenarios**

1. **Scenario:** Analyze, then generate, chained on a file
   - Given an analyzed source
   - When the agent generates test data
   - Then it passes the analysis output's schema *file path* — never
     inline content — and keeps the output link between the two steps

2. **Scenario:** Full pipeline via background job
   - Given a reachable target and available source
   - When the agent starts the pipeline
   - Then it polls the returned job id until done/error, then fetches
     the result and judges pass/fail from the correlation report

3. **Scenario:** Gate baseline, then regression
   - Given a first gate run with no baseline
   - When a later gate run checks regression
   - Then the later run uses the first run's report as its baseline,
     and exit 0/1/2 are interpreted as pass / regression / infra

4. **Scenario:** Agent mode checks the container first
   - Given the user asks for agent mode
   - When the agent starts work
   - Then it checks container status before starting, and starts the
     container only if it is not up

5. **Scenario:** Traces read first, prune only on request
   - Given a trace question
   - When the agent answers it
   - Then it queries before pruning, and prunes only when asked

6. **Scenario:** Concurrent calls do not clobber each other
   - Given two calls running at once with no explicit output
   - When both complete
   - Then each wrote to its own isolated output, and neither overwrote
     the other

7. **Scenario:** Evidence, not impressions
   - Given a finished workflow
   - When the agent reports
   - Then the report names the tool, job id/output, exit code, and the
     specific report field that supports the conclusion

**Acceptance criteria:** AC-8.1, AC-8.2, AC-8.3, AC-8.4, AC-9.1, AC-9.2,
AC-9.3, AC-10.1, AC-10.2, AC-11.1, AC-11.2, AC-12.1, AC-12.2

**Out of scope:** What the pipeline/gate do internally (existing SRSs);
new workflows beyond the six (add via US-6 drift guard).

---

### US-5: Agent recovers from the common failures and stays safe

**Story:** As an external agent, I want the likely failures named with a
next step each, and clear defaults for what to ask, leave alone, or
only change on request, so that I recover instead of guessing or
overriding settings I was not given.

**Priority:** Must

**Independent test:** Feed an agent a null result, an unknown job id,
and a gate exit 2 in turn; each time it takes the documented next step
and asks for missing target/source instead of inventing them.

**Functional requirements:** FR-13 (US-5), FR-14 (US-5), FR-15 (US-5)

**Acceptance scenarios**

1. **Scenario:** Empty analysis result
   - Given an analysis returns no schemas
   - When the agent continues
   - Then it reads the returned output tail and checks the source
     first — it does not invent forms or fields

2. **Scenario:** Unknown or stale job id
   - Given a job id the server does not know
   - When the agent polls it
   - Then it uses the exact id from the start call, or restarts the
     run if the server restarted — it never guesses an id

3. **Scenario:** Defaults and state-changing tools
   - Given no LLM settings supplied by the user
   - When the agent calls a tool
   - Then LLM settings stay at defaults, keys are never pasted into
     reports, and state-changing tools run only when the workflow
     calls for them

4. **Scenario:** No MCP client available
   - Given the agent has only a shell
   - When it needs the same capability
   - Then the CLI equivalent table gives the matching command

**Acceptance criteria:** AC-13.1, AC-13.2, AC-14.1, AC-14.2, AC-14.3,
AC-15.1

**Out of scope:** Tuning LLM prompts or the gate's internal retries.

---

### US-6: Maintainer keeps the skill truthful when the server changes

**Story:** As a maintainer, I want an automated check that fails the
moment the server gains, loses, or renames a tool or parameter, so that
the skill cannot quietly go stale between releases.

**Priority:** Must

**Independent test:** Add a dummy tool to the server, run the check,
and confirm it fails naming the missing tool; restore it and confirm
green again.

**Functional requirements:** FR-16 (US-6), FR-17 (US-6)

**Acceptance scenarios**

1. **Scenario:** Server changes, skill stale
   - Given a tool or parameter added/renamed in the server
   - When the automated check runs
   - Then it fails until the skill documents the new name — and passes
     again once it does

2. **Scenario:** Config examples stay valid
   - Given a registration example in the skill
   - When the automated check parses it
   - Then it is valid JSON, stdio, and uses an agreed command/args

3. **Scenario:** Skill is findable from the project docs
   - Given a reader in the project README's MCP section
   - When they follow the link
   - Then they land on the skill

**Acceptance criteria:** AC-16.1, AC-16.2, AC-16.3, AC-17.1

**Out of scope:** Auto-generating the skill from the server (Phase B
rejected this — see architecture solution §1.1); the check guards a
hand-written skill, it does not write it.

## 3. Functional requirements

Stable IDs. All Must. AC IDs use the FR number (`AC-<FR>.<n>`).

| ID | Requirement | Trace |
|---|---|---|
| FR-1 | The skill is one self-contained file whose trigger description names superApp, MCP, and the jobs it covers (analyze, generate, pipeline, gate, traces, OpenHands), and copying that one file alone is enough to use it. | (US-1) |
| FR-2 | Install is documented end-to-end in order: prerequisites (Python 3.12+), obtain the repo, isolated environment, editable install, verify the entry point runs, and reinstall after any pull. | (US-1) |
| FR-3 | Optional prerequisites are conditional: browser automation only for a full (non-analysis-only) run; Docker/container only for agent mode. | (US-1) |
| FR-4 | Registration for a generic MCP client is documented as a stdio server named `superApp` with command `superApp` and args `["mcp"]`, plus the no-args equivalent entry point, plus an absolute-path variant when the command is not on PATH, and a restart-the-client requirement. | (US-2) |
| FR-5 | A Claude Code shortcut is documented, and config-file locations are deferred to each client's own docs. | (US-2) |
| FR-6 | Discovery is instructed as: list tools and confirm the exposed set matches the reference; if listing is unavailable, the reference table is the contract; a mismatch means stale registration. | (US-3) |
| FR-7 | The tool reference covers **every** tool the server exposes (11 at baseline): blocking vs background, purpose, exact parameter names with required/optional status and defaults, return shape, and exit-code semantics where they apply. | (US-3) |
| FR-8 | Six workflows are documented in order with prerequisites: (W1) source-only analyze, (W2) analyze → generate, (W3) full pipeline, (W4) evaluation gate, (W5) agent mode, (W6) traces. W2 passes a schema *file path*; W5 checks container status before starting. | (US-4) |
| FR-9 | Background jobs: a `*_start` call returns only a job id and output; poll with that exact id until `done`/`error`, then fetch the result; jobs live in the server process, so a restart invalidates the id. | (US-4) |
| FR-10 | Output isolation: omit output for an isolated per-call directory (under `superApp_output/mcp-runs/`); pass an explicit output only when a later step depends on the first or a baseline must be preserved. | (US-4) |
| FR-11 | Reporting is evidence-based: name tool, job id/output, exit code, and the specific report field; judge pass/fail from the correlation/gate report, not the output tail alone; a blocked step names its blocker. | (US-4) |
| FR-12 | Gate guidance preserves the gate contract: first run establishes a baseline (no baseline argument), later runs pass the prior run's `gate_report.json`; exit `0` pass, `1` regression, `2` infra error; trial count `n` is 5–10, default 7. | (US-4) |
| FR-13 | An error table maps at least five symptoms to likely cause and next step, including null schemas/test data → read the output tail; unknown job id; job stuck running; gate exit 2; container tools failing. | (US-5) |
| FR-14 | Safety defaults: ask for target/source when not given (never invent URLs, ports, or field names); leave LLM url/model/key at defaults unless supplied; never paste keys into reports; state-changing tools (`openhands_start`/`openhands_stop`, `traces_prune`) only when the workflow calls for them. | (US-5) |
| FR-15 | A CLI-equivalence table maps each tool (or tool group) to its blocking CLI command for agents with no MCP client. | (US-5) |
| FR-16 | An automated drift guard parses the server's tool definitions and fails unless every tool and every parameter name appears in the skill; it also validates the JSON config examples (valid, stdio, agreed command/args), requires the install/register/polling and workflow sections, and rejects placeholders. | (US-6) |
| FR-17 | The project README's MCP section links the skill file. | (US-6) |

## 4. Acceptance criteria

Testable; verification method per AC: **test** (automated), **demo** (run it),
**inspection** (read the artifact).

| AC | Statement | Method |
|---|---|---|
| AC-1.1 | Skill file has YAML frontmatter with `name: superapp-mcp` and a trigger description naming superApp, MCP, and the covered jobs. | test |
| AC-1.2 | Copying the single skill file alone is sufficient — the skill names no companion file it depends on. | inspection |
| AC-2.1 | Install section documents, in order: obtain repo → isolated environment → editable install → verify entry point; Python 3.12+ prerequisite stated. | inspection |
| AC-2.2 | Install section states to reinstall after a pull. | inspection |
| AC-2.3 | Install is verified before registration: the entry point runs (e.g. `superApp --help`) as the last install step. | inspection |
| AC-3.1 | Browser-automation install is conditional on a full run; Docker/compose conditional on agent mode. | inspection |
| AC-4.1 | Generic config example is valid JSON: `mcpServers.superApp` = command `superApp`, args `["mcp"]`. | test |
| AC-4.2 | No-args equivalent entry point (`superApp-mcp`) is documented. | inspection |
| AC-4.3 | Absolute-path variant for a command not on PATH is documented. | inspection |
| AC-4.4 | Restart-the-client-after-editing-config requirement is stated. | inspection |
| AC-5.1 | Claude Code shortcut (`claude mcp add superApp -- superApp mcp`) is documented. | inspection |
| AC-5.2 | Skill defers config-file locations to each client's docs. | inspection |
| AC-6.1 | Discovery steps list tools and require the exposed set to match the reference; mismatch = stale registration. | inspection |
| AC-6.2 | Listing-unavailable fallback to the reference table is documented. | inspection |
| AC-6.3 | Tool/parameter names are exact; "do not guess or rename" is stated. | inspection |
| AC-7.1 | All 11 baseline tools appear in the reference with purpose, parameters, and return shape; the drift-guard test enforces this against the server. | test |
| AC-7.2 | Defaults documented include at least: variations 3, gate `n` 7 (5–10), trace retention 90 days, gate suite default, `mode` scripted default. | inspection |
| AC-7.3 | Blocking tools are distinguished from background (`*_start`) tools. | inspection |
| AC-8.1 | All six workflows W1–W6 are present, in order, each with prerequisites. | test |
| AC-8.2 | W2 passes the schema file path (never inline JSON) from the `analyze` output. | inspection |
| AC-8.3 | W4 establishes a baseline first, then regression-checks against the prior `gate_report.json`. | inspection |
| AC-8.4 | W5 checks container status before starting the pipeline in agent mode. | inspection |
| AC-9.1 | `*_start` return shape (job id + output only) and poll-until-done/error rule are documented. | inspection |
| AC-9.2 | Polling is followed by fetching the result; no busy-poll, no second job while one runs. | inspection |
| AC-9.3 | Job ids are in-memory per server process; a restart invalidates them. | inspection |
| AC-10.1 | Isolated per-call output default under `superApp_output/mcp-runs/` is documented. | test |
| AC-10.2 | Explicit output is required only when a later step depends on the first or a baseline must be preserved. | inspection |
| AC-11.1 | Reporting rule requires tool, job id/output, exit code, and the specific supporting field. | inspection |
| AC-11.2 | Pass/fail is judged from the correlation/gate report, not the output tail alone. | inspection |
| AC-12.1 | Exit codes `0` pass, `1` regression, `2` infra are documented. | test |
| AC-12.2 | `n` bounds 5–10, default 7, are documented. | inspection |
| AC-13.1 | Error table covers at least five symptoms with cause and next step. | inspection |
| AC-13.2 | Null schemas/test data → read `stdout_tail` first is documented. | inspection |
| AC-14.1 | Ask for target/source; never invent URLs, ports, or field names. | inspection |
| AC-14.2 | LLM settings stay at defaults unless supplied; keys never pasted into reports. | inspection |
| AC-14.3 | State-changing tools run only when the workflow calls for them. | inspection |
| AC-15.1 | CLI-equivalence table covers analyze, generate, run, gate, traces, and OpenHands tools. | inspection |
| AC-16.1 | Adding/renaming a tool or parameter in the server fails the drift-guard test until the skill documents it. | test |
| AC-16.2 | Every JSON config block in the skill parses as valid JSON and uses an agreed stdio command/args. | test |
| AC-16.3 | The drift guard requires install/register/polling and workflow sections and rejects placeholders. | test |
| AC-17.1 | README MCP section links `skills/superapp-mcp/SKILL.md`. | test |

**Traceability (US → FR → AC):** US-1 → FR-1, FR-2, FR-3 → AC-1.1, AC-1.2,
AC-2.1, AC-2.2, AC-2.3, AC-3.1 · US-2 → FR-4, FR-5 → AC-4.1, AC-4.2, AC-4.3,
AC-4.4, AC-5.1, AC-5.2 · US-3 → FR-6, FR-7 → AC-6.1, AC-6.2, AC-6.3, AC-7.1,
AC-7.2, AC-7.3 · US-4 → FR-8, FR-9, FR-10, FR-11, FR-12 → AC-8.1, AC-8.2,
AC-8.3, AC-8.4, AC-9.1, AC-9.2, AC-9.3, AC-10.1, AC-10.2, AC-11.1, AC-11.2,
AC-12.1, AC-12.2 · US-5 → FR-13, FR-14, FR-15 → AC-13.1, AC-13.2, AC-14.1,
AC-14.2, AC-14.3, AC-15.1 · US-6 → FR-16, FR-17 → AC-16.1, AC-16.2, AC-16.3,
AC-17.1. Every FR traces to ≥1 US; every US has ≥1 FR.

**AC → evidence mapping (REVIEW PROTOCOL v1.1 rule B).** Every AC maps to
a named test or evidence artifact — no AC is deferred without one. The
baseline evidence is the existing `tests/test_superapp_skill.py` (6 tests)
plus `tests/test_mcp_server.py`; Phase B names the exact checks:

- AC-1.1, AC-4.1, AC-7.1, AC-8.1, AC-10.1, AC-12.1, AC-16.1, AC-16.2,
  AC-16.3, AC-17.1 → `tests/test_superapp_skill.py` (AST drift guard,
  JSON-config parse, section/workflow presence, README link)
- AC-1.2, AC-2.1–2.3, AC-3.1, AC-4.2–4.4, AC-5.1, AC-5.2, AC-6.1–6.3,
  AC-7.2, AC-7.3, AC-8.2–8.4, AC-9.1–9.3, AC-10.2, AC-11.1, AC-11.2,
  AC-12.2, AC-13.1, AC-13.2, AC-14.1–14.3, AC-15.1 → inspection of
  `skills/superapp-mcp/SKILL.md` against this SRS (Phase B checklist,
  `docs/sdlc/EYWA-452-architecture-solution.md` §5)
- Live demo (Phase B, VERIFY): `list_tools()` on a started server returns
  exactly the 11 documented tools; one W1 `analyze` call against a local
  fixture source returns schemas and an isolated output dir.

## 5. Non-functional requirements

- **NFR-1 Truthfulness.** The skill must never document a tool, parameter,
  default, or return shape the server does not have (FR-7, FR-16,
  AC-7.1, AC-16.1). Truth is enforced by the drift guard, not by memory.
- **NFR-2 Machine readability.** Written for an agent reader first:
  exact names in backticks, no placeholders, no "easy/fast" claims, one
  normative order (Install → Register → Discover → Run → Report).
- **NFR-3 Portability.** No host-specific absolute path is the primary
  registration; no client is assumed (generic shape first, shortcut
  second); no network assumption beyond the public repo and the
  defaults already documented in the repo.
- **NFR-4 Safety / privacy.** LLM defaults are left alone and keys are
  never echoed into reports (FR-14); state-changing calls are explicit
  (FR-14, AC-14.3). The skill adds no new dependency, port, or service.
- **NFR-5 Maintainability.** One file, hand-written, guarded by one test
  file (FR-1, FR-16). Editing the skill must not require editing code.

## 6. Success criteria

Measurable, technology-agnostic:

1. A fresh external agent, given only the skill, reaches a verified
   install and a registered, listable server (AC-1.1, AC-2.1, AC-4.1).
2. The exposed tool set matches the skill exactly (11 at baseline) and
   the drift guard fails within one test run of any server change
   (AC-7.1, AC-16.1).
3. All six workflows are executable from the skill alone, with
   prerequisites and evidence rules (AC-8.1, AC-11.1).
4. The gate contract survives the skill: baseline → regression with
   exit 0/1/2 and `n` 5–10 (AC-12.1, AC-12.2).
5. No placeholders, no invented values, no host-specific primary path
   (AC-16.3, AC-14.1).

## 7. Data / entities (conceptual only)

No schema or format here — those are Phase B.

- **Skill** — one self-contained, triggerable document (FR-1). The
  contract an external agent reads before calling anything.
- **MCPTool** — one callable operation: name, parameters (required /
  optional, defaults), return shape, blocking or background (FR-7).
- **Workflow** — an ordered, prerequisite-guarded sequence of tool
  calls for one job (W1–W6, FR-8).
- **Job** — a background run identified by an id, with status
  `running` / `done` / `error` and a final result (FR-9).
- **OutputSet** — the artifacts of one call, isolated per call unless
  a later step depends on it (FR-10).
- **Baseline** — a prior gate report reused by a later gate run to
  compare against (FR-12).

```mermaid title="EYWA-452 conceptual entities"
erDiagram
  SKILL ||--o{ WORKFLOW : "guides"
  WORKFLOW ||--o{ MCPTA : "uses"
  MCPTA }o--|| SERVER : "exposed by"
  WORKFLOW ||--o{ JOB : "starts (background tools)"
  JOB ||--|| OUTPUTSET : "produces"
  WORKFLOW ||--o{ BASELINE : "reuses (gate)"
```

*Figure 1 — Conceptual entities. Covers FR-1, FR-7, FR-8, FR-9, FR-10, FR-12.*

## 8. Interfaces (requirement level only)

- **Skill discovery interface.** Trigger description only (FR-1,
  AC-1.1); the client loads the single file when a task matches.
- **Client registration interface.** Generic stdio server map
  (`mcpServers.superApp`, FR-4) plus the no-args equivalent and the
  absolute-path variant; client-specific shortcut (FR-5). Restart after
  editing (AC-4.4).
- **Tool interface.** Every tool: exact name, parameters with
  required/optional status and defaults, return shape (FR-7). Blocking
  tools return immediately; `*_start` tools return a job id (FR-9).
- **Job interface.** Poll by exact id until `done`/`error`, then fetch
  the result; ids are per server process (FR-9, AC-9.3).
- **Output interface.** Isolated per call by default; explicit output
  only when chained or a baseline must be preserved (FR-10).
- **CLI fallback interface.** One blocking CLI command per tool/group
  (FR-15).

## 9. Scope

**In scope:** FR-1–FR-17 — discoverability and single-file portability,
install, generic + shortcut registration, tool discovery and reference,
six workflows, job polling, output isolation, evidence reporting, gate
contract, error table, safety defaults, CLI fallback, drift guard, and
the README link. Baseline: the 11 tools and six workflows as delivered
in `0b8684e`.

**Explicitly out:** server/CLI/pipeline/gate internals; adding or
renaming tools; new workflows; publishing beyond the repo (Q2);
auto-generating the skill; hosting, auth, or a hosted MCP endpoint;
client-specific config files beyond the generic shape + Claude shortcut.

## 10. Constraints and assumptions

**Constraints**

- C-1. The server exposes exactly the tools in `src/mcp_server.py`
  (11 at baseline); the skill documents them, never invents them
  (FR-7, FR-16).
- C-2. Gate contract is public: exit `0`/`1`/`2`, `n` 5–10 default 7,
  baseline = prior `gate_report.json` (FR-12).
- C-3. Python 3.12+ and an editable install (FR-2); `pip install -e .`
  must be re-run after a pull.
- C-4. Jobs are in-memory in the server process; there is no job
  registry to survive a restart (FR-9).
- C-5. One normative order: Install → Register → Discover → Run a
  workflow → Report from evidence.

**Assumptions**

- A-1. The delivered skill at `0b8684e` is the baseline, not a draft
  to be rewritten; Phase B verifies and touches it only on approval
  changes.
- A-2. External clients support the generic stdio server map or the
  Claude shortcut; other clients defer to their own docs (FR-5).
- A-3. The `superApp` command is on PATH after install, or the
  absolute-path variant is used (FR-4).
- A-4. `openspec` CLI is not on PATH in this worktree, as in EYWA-418 /
  EYWA-421 — the change is hand-authored in the existing layout.

**Open questions for Terry (flagged, not guessed)**

- Q1. Approve the baseline scope: 11 tools, six workflows (W1–W6), one
  self-contained file? Reply "approved" (or "approved with changes").
  **Answered:** Terry — "approve the baseline scope" (2027-01-02). Q1
  approved as written; Q2–Q4 below remain open with their defaults.
- Q2. Publishing: repo-only + copy instruction (recommended — zero
  maintenance), or also install into a shared skills directory /
  registry? Default until answered: repo-only.
- Q3. Points for this card (proposed: 5 — documentation + guard tests
  only, no runtime change).
- Q4. Should LEF be named explicitly as a second consumer in the
  skill, or stay implicit (it already uses the same tools)?

## 11. Diagrams (WHAT level only)

```mermaid title="External agent: find, install, register, run"
flowchart LR
  AGENT["External agent"] -->|"trigger matches"| SKILL["Skill (one file)"]
  SKILL -->|"install steps"| CLI["superApp CLI"]
  CLI -->|"register stdio server"| CLIENT["Agent's MCP client"]
  CLIENT -->|"list tools"| SERVER["MCP server (11 tools)"]
  SERVER -->|"W1-W6 workflows"| RUN["Run + evidence report"]
  AGENT -->|"human supplies target/source"| RUN
```

*Figure 2 — Actors and flow. Covers FR-1, FR-2, FR-4, FR-6, FR-8, FR-11.*

```mermaid title="Background job: start, poll, fetch result"
flowchart TD
  START["*_start call"] -->|"returns only job_id + output"| POLL["Poll job_status(exact id)"]
  POLL -->|"running"| POLL
  POLL -->|"done / error"| RESULT["job_result(job_id)"]
  RESULT -->|"correlation / gate report"| REPORT["Evidence report"]
```

*Figure 3 — Job discipline. Covers FR-9, FR-11, AC-9.1, AC-9.2.*
