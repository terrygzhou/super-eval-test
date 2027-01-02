# EYWA-452 — Architecture Solution: superapp-mcp skill for external agents

**Phase:** B — Architecture Solution (HLD + LLD + task plan). Derives from
the Phase A SRS (`docs/sdlc/EYWA-452-srs.md`) and
`openspec/changes/eywa-452-superapp-mcp-skill/` (identical US/FR/AC/TC
IDs). **Status:** Q1 approved — Terry: "approve the baseline scope"
(2027-01-02); Q2–Q4 (SRS §10) remain open with their documented
defaults (repo-only publishing; 5 points proposed; LEF implicit).
`design_review` may start on the approved baseline. The baseline was
already delivered in commit `0b8684e`, so Phase B is a verification
design: confirm every AC against the delivered artifact, and rework
only where approval or a check says so.
**Sources (read):** SRS; `skills/superapp-mcp/SKILL.md` (259 lines,
8 sections); `src/mcp_server.py` (11 tools); `tests/test_superapp_skill.py`
(6 tests); `README.md` MCP section; `src/cli.py` `mcp` / `openhands-*`;
`pyproject.toml` entry points. `openspec` CLI not on PATH — change
hand-authored in the existing layout; `openspec validate` is Task 1.

## 1. Solution overview

### 1.1 Decision

| Option | Verdict | Rationale |
|---|---|---|
| **(a) One hand-written skill file + AST drift guard** | **Chosen** | Single file = copyable anywhere (FR-1); the guard (`tests/test_superapp_skill.py`) keeps it honest when `src/mcp_server.py` changes (FR-16). Already delivered; no runtime change. |
| (b) Generated skill from the server | Rejected | Generation would need a template + a build step to keep current; hand-written + guard is simpler and the guard already catches drift. Revisit only if tools pass ~20. |
| (c) Multi-file skill bundle | Rejected | Breaks FR-1: one file alone must suffice. |
| (d) README only | Rejected | No trigger description — an agent client cannot discover it as a skill (FR-1). README links the skill (FR-17) instead. |

**ADR-lite (Type 2, team scope):** the skill is documentation, not code —
a two-way door: wording can change freely, but tool/parameter names are
the public contract and only change when the server changes. Recorded
here; promote to a standalone ADR only if a future server rename forces
a breaking skill revision.

### 1.2 Traceability: US → FR/AC → HLD → LLD → task → TC

| US | FR / AC | HLD | LLD | Task | TC |
|---|---|---|---|---|---|
| US-1 | FR-1, FR-2, FR-3 · AC-1.1, AC-1.2, AC-2.1–2.3, AC-3.1 | §2.1 single-file skill | frontmatter + §1 Install | T1 | TC-US1-01…03 |
| US-2 | FR-4, FR-5 · AC-4.1–4.4, AC-5.1, AC-5.2 | §2.1 | §2 Register + JSON blocks | T1 | TC-US2-01…03 |
| US-3 | FR-6, FR-7 · AC-6.1–6.3, AC-7.1–7.3 | §2.2 thin adapter over CLI | §3 tool reference + `*_tools()` AST parse | T2 | TC-US3-01…03 |
| US-4 | FR-8–FR-12 · AC-8.1–8.4, AC-9.1–9.3, AC-10.1, AC-10.2, AC-11.1, AC-11.2, AC-12.1, AC-12.2 | §2.3 workflows + job polling | §5 workflows, §6 isolation | T3 | TC-US4-01…05 |
| US-5 | FR-13–FR-15 · AC-13.1, AC-13.2, AC-14.1–14.3, AC-15.1 | §2.3 | §7 error/safety, §8 CLI fallback | T4 | TC-US5-01…04 |
| US-6 | FR-16, FR-17 · AC-16.1–16.3, AC-17.1 | §2.2 guard as contract | `tests/test_superapp_skill.py`, README link | T2, T5 | TC-US6-01…03 |

## 2. HLD

### 2.1 Context (C4 L1)

```mermaid title="HLD context: external agent, skill, MCP server, CLI"
flowchart LR
  HUMAN["Human user<br/>(supplies target/source)"] --> AGENT["External agent<br/>(any MCP client)"]
  AGENT -->|"trigger match"| SKILL["skills/superapp-mcp/SKILL.md<br/>(one file, frontmatter trigger)"]
  SKILL -->|"install / register steps"| CLIENT["Agent's MCP client<br/>(stdio mcpServers.superApp)"]
  CLIENT -->|"11 tools"| SERVER["MCP server<br/>src/mcp_server.py (stdio)"]
  SERVER -->|"shells out"| CLI["superApp CLI<br/>run / analyze / gate / traces / openhands-*"]
  CLI -->|"JSON artifacts"| SERVER
  SERVER -->|"job_id / reports"| AGENT
```

*Figure 1 — C4 L1. Covers FR-1, FR-2, FR-4, FR-6, FR-7, FR-15.*

No new component: the skill is a document, the server is a thin adapter
over the existing CLI spine. Nothing is hosted; the only transport is
stdio, launched by the client from the installed `superApp` entry point
(`pyproject.toml`: `superApp-mcp = "src.mcp_server:main"`).

### 2.2 The guard is the contract — FR-16, FR-7

`tests/test_superapp_skill.py` parses `src/mcp_server.py` with `ast`,
collecting every `@mcp.tool()` function and its parameter names, then
asserts each name appears in backticks in the skill. Adding, renaming,
or removing a tool/parameter in the server therefore fails the suite
until the skill is updated — the skill cannot drift silently, and the
server never follows the skill. The same file validates the JSON config
blocks (valid JSON, stdio, agreed command/args), requires the
install/register/polling and workflow sections, rejects placeholders,
and checks the README link. It does not generate the skill (option (b)
rejected in §1.1).

### 2.3 Workflows and job discipline — FR-8, FR-9, FR-11, FR-12

Six workflows, one normative order (Install → Register → Discover →
Run → Report):

```mermaid title="HLD: six workflows over blocking and background tools"
flowchart TD
  W1["W1 analyze (blocking)"] --> W2["W2 analyze -> generate<br/>(schema file path, chained output)"]
  W1 --> W3["W3 run_pipeline_start -> poll -> job_result<br/>(judge from correlation report)"]
  W3 --> W4["W4 gate_start baseline -> regression<br/>(exit 0/1/2, n 5-10)"]
  W3 --> W5["W5 openhands_status -> run_pipeline_start mode=agent"]
  AGENT["Agent"] --> W6["W6 traces_query; traces_prune only on request"]
```

*Figure 2 — Workflows. Covers FR-8, FR-9, FR-11, FR-12.*

Background tools (`run_pipeline_start`, `gate_start`) return only
`{"job_id", "output"}`; `_JOBS` is in-memory in the server process
(`src/mcp_server.py`), so polling uses the exact id from the start
call, in the same session, until `done`/`error`, then `job_result`
parses `gate_report.json` / `logs/correlation_report.json`. Omit
`output` for an isolated `superApp_output/mcp-runs/<tool>-<uuid>`
directory (`_isolated_output`); pass it explicitly only to chain
W2 or preserve a gate baseline (FR-10).

### 2.4 Tech choices, NFRs, risks

| Choice | Rationale |
|---|---|
| Single Markdown file, YAML frontmatter | Agent Skills convention; trigger description is the discovery interface (FR-1). |
| `ast` parse of `mcp_server.py`, not import | Works without the `mcp` package installed; checks names, not behaviour. Behaviour stays covered by `tests/test_mcp_server.py`. |
| Hand-written reference, guarded | Human-readable workflows; drift is caught, not generated away (§1.1). |
| stdio only | No host/port/auth to configure; matches both entry points. |

**NFRs.** Truthfulness: NFR-1 via the guard, not review memory.
Portability: NFR-3 — primary registration uses bare `superApp`;
absolute path is a variant. Safety: NFR-4 — defaults, no key echo,
state-changing tools on request only. Maintainability: NFR-5 — one
skill file, one test file, no code change to edit the skill.

**Risks.** Skill prose passes the guard but misdescribes a default →
T3/T4 inspection checklist covers defaults (AC-7.2) and workflow
order; guard is name-level, prose is verified once here, then by the
in_review gate. `list_tools()` needs a live server → Phase B demo
(T5) verifies the 11-tool set once; the AST test is the daily check.
Publishing (Q2) unanswered → repo-only default; no build impact.

## 3. LLD

### 3.1 Skill file — `skills/superapp-mcp/SKILL.md`

Frontmatter (trigger contract, FR-1):

```yaml
name: superapp-mcp
description: >-
  Use the superApp MCP server to test a web app from any agent client:
  discover and install ... (names superApp, MCP, Playwright E2E,
  form schemas, test-data generation, evaluation gate, OpenHands)
```

Body, section → requirement map (existing, verified in T1–T4):

| Skill section | Covers |
|---|---|
| §1 Install (clone, venv, `pip install -e .`, verify, reinstall after pull; conditional `playwright install` / Docker) | FR-2, FR-3, AC-2.1–2.3, AC-3.1 |
| §2 Register (generic `mcpServers` JSON, no-args `superApp-mcp`, absolute-path variant, `claude mcp add`, restart note) | FR-4, FR-5, AC-4.1–4.4, AC-5.1, AC-5.2 |
| §3 Discover (list tools, confirm set, fallback table, exact names) | FR-6, AC-6.1–6.3 |
| §4 Tool reference (blocking table + background table, params/returns/defaults) | FR-7, AC-7.1–7.3 |
| §5 Workflows W1–W6 | FR-8, FR-9, FR-11, FR-12 |
| §6 Output and isolation | FR-10, AC-10.1, AC-10.2 |
| §7 Error handling table | FR-13, AC-13.1, AC-13.2 |
| §8 Safety and reporting; Quick reference (CLI equivalents) | FR-14, FR-15, AC-14.1–14.3, AC-15.1 |

No other file is needed to use the skill (AC-1.2): the only external
references are the public repo URL and each client's own docs.

### 3.2 Drift guard — `tests/test_superapp_skill.py`

```python
def _tools() -> dict[str, list[str]]:
    """{tool name: [parameter names]} for every @mcp.tool() in mcp_server.py,
    via ast — posonly + regular + kwonly args, decorator attribute 'tool'."""
def _frontmatter(text) -> str: ...   # text between leading --- fences
def test_skill_exists_and_frontmatter_is_triggerable(): ...  # name + description
def test_every_server_tool_and_parameter_is_documented(): ...  # 11 tools, backticked names
def test_skill_documents_install_register_and_polling(): ...  # needles incl. clone/pip/mcpServers/job_*
def test_skill_documents_all_workflows_and_exit_codes(): ...  # W1-W6, exit 0/1/2, 5-10
def test_skill_json_config_blocks_are_valid_and_use_stdio(): ...  # json.loads every ```json block
def test_skill_has_no_placeholders_and_readme_links_it(): ...  # TODO/TBD/... + README link
```

Adding a test: one needle or one assertion per new AC — no new
fixture needed. If `_tools()` ever misses a tool, the `len(tools) == 11`
assertion fails first; that constant is the baseline count, bumped
deliberately when a tool is added (T2).

### 3.3 README link — FR-17

`README.md` MCP section links `skills/superapp-mcp/SKILL.md` (one
line, asserted by `test_skill_has_no_placeholders_and_readme_links_it`).

### 3.4 Failure handling

The skill's §7 table is the behaviour, not error handling in code:
null `schemas`/`test_data` → read `stdout_tail`; `unknown job_id` →
exact id from the start call, restart if the server restarted;
stuck `running` → keep polling, do not duplicate; gate exit 2 →
check `stdout_tail` and suite dir; `openhands_*` failure → confirm
Docker, retry `openhands_status`. Server-side, `_isolated_output`
prevents concurrent clobbering and `_read_json` returns `None` for a
missing/invalid artifact, which the skill turns into "read
`stdout_tail`".

## 4. Task plan

Owner for all tasks: Chief Engineer (BUILD). Baseline is delivered, so
each task is a verify-and-fix cycle: run the named evidence, fix the
skill (never the server) if it disagrees, and only touch
`src/mcp_server.py` if Terry's approval changes scope. TC IDs from
`test-cases.md`; AC IDs from the SRS. No task changes the CLI flag
surface, the gate exit contract, or the 11-tool set unless approved.

| Task | Title | Done when | TC IDs |
|---|---|---|---|
| T1 | `openspec validate` + frontmatter / install / register verification | `openspec validate eywa-452-superapp-mcp-skill` passes or layout delta recorded; AC-1.1, AC-2.1–2.3, AC-3.1, AC-4.1–4.4, AC-5.1, AC-5.2 inspected against the skill | TC-US1-01…03, TC-US2-01…03 |
| T2 | Drift guard + tool reference verification | `tests/test_superapp_skill.py` green (6 tests); live `list_tools()` returns exactly the 11 documented tools; adding a dummy tool fails the guard, removing it restores green | TC-US3-01…03, TC-US6-01, TC-US6-02 |
| T3 | Workflow verification (W1–W4) | W1 `analyze` demo against a local fixture returns schemas + isolated output; W2 path-chaining, W4 baseline→regression, and AC-7.2 defaults inspected; poll discipline (AC-9.1–9.3) confirmed | TC-US4-01…04 |
| T4 | Agent-mode, traces, error/safety, CLI fallback verification | W5 status-first, W6 query-before-prune, §7 table ≥5 rows, safety defaults, CLI table inspected; no skill edit needed unless a check fails | TC-US4-05, TC-US5-01…04 |
| T5 | Full suite + README link + handoff evidence | Full `pytest` green (baseline re-stated from the merged head; pre-existing `defusedxml` failure noted if still present); AC-17.1 checked; verify comment records test counts + live demo | TC-US6-03, TC-US4-02 (evidence) |

Full done-criteria, dependencies, and test expectations per task:
`openspec/changes/eywa-452-superapp-mcp-skill/tasks.md`. Human input
needed only at T1 (Terry's SRS approval, Q1–Q4) and T5 (verify
record). No other Terry decision blocks BUILD.

## 5. Test cases

`test-cases.md` (change dir + `docs/sdlc/EYWA-452-test-cases.md`,
identical): 21 TCs — US-1: 3, US-2: 3, US-3: 3, US-4: 5, US-5: 4,
US-6: 3. Every US acceptance scenario has ≥1 TC; every TC cites a US
and ≥1 AC; tasks cite TC IDs; no TC without a US. Most evidence is
`tests/test_superapp_skill.py` (existing) or inspection of the skill
against the SRS; the live W1 demo is the only run-against-server TC.

## 6. Deferred to BUILD (with reasons)

- `openspec validate` (CLI not on PATH in this worktree, as EYWA-418/421).
- Publishing beyond the repo (Q2) and LEF naming (Q4) — approval, not build.
- Auto-generation (option (b)) — only if the tool count passes ~20.
- Any new workflow — via the drift guard (US-6), never ad hoc.
