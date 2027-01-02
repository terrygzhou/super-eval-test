# EYWA-452 — Phase B test cases (superapp-mcp skill)

Derives from the SRS (`docs/sdlc/EYWA-452-srs.md`). One TC per US
acceptance scenario, plus edge cases. Every TC cites a US and an AC;
every task in `tasks.md` cites its TC IDs. Evidence is the existing
`tests/test_superapp_skill.py` (AST drift guard) plus inspection of
`skills/superapp-mcp/SKILL.md` against the SRS; one live demo (W1
`analyze`) runs against a real server. Most checks are documentation
checks — a TC passes when the skill says exactly what the AC requires
and, where a test exists, the test is green.

## US-1: External agent discovers and installs on its own

## TC-US1-01: Single self-contained skill triggers on superApp/MCP

**User story:** US-1

**Traces to:** FR-1 (US-1), AC-1.1

**Type:** unit

**Priority:** Must

**Preconditions:** `skills/superapp-mcp/SKILL.md` and `src/mcp_server.py` present.

**Steps (Given / When / Then):**

1. Given the skill file
2. When the frontmatter is parsed
3. Then `name: superapp-mcp` and a description naming superApp, MCP, and the covered jobs are present

**Expected result:** `test_skill_exists_and_frontmatter_is_triggerable` passes.

**Evidence:** `tests/test_superapp_skill.py` — `test_skill_exists_and_frontmatter_is_triggerable`

**Status:** Not run

---

## TC-US1-02: Fresh install documented in order, verified before registration

**User story:** US-1

**Traces to:** FR-2 (US-1), AC-2.1, AC-2.2, AC-2.3

**Type:** inspection

**Priority:** Must

**Preconditions:** Read `skills/superapp-mcp/SKILL.md` §1 only.

**Steps (Given / When / Then):**

1. Given no superApp installed
2. When §1 is followed in order
3. Then prerequisites (Python 3.12+), repo, isolated environment, editable install, entry-point verification, and reinstall-after-pull appear in that order

**Expected result:** All six elements present in order; verification (`superApp --help`) precedes §2 Register.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` §1 against SRS AC-2.1–2.3 (Phase B T1 checklist).

**Status:** Not run

---

## TC-US1-03: Optional dependencies only when the workflow needs them

**User story:** US-1

**Traces to:** FR-3 (US-1), AC-3.1

**Type:** inspection

**Priority:** Must

**Preconditions:** Read `skills/superapp-mcp/SKILL.md` §1.

**Steps (Given / When / Then):**

1. Given a source-only (W1) workflow
2. When §1's optional-dependency list is read
3. Then browser automation is conditional on a full run and Docker/compose on agent mode only

**Expected result:** Neither optional prerequisite is presented as always required.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` §1 against SRS AC-3.1 (Phase B T1 checklist).

**Status:** Not run

---

## US-2: Agent registers the server in its own client

## TC-US2-01: Generic config is valid JSON, stdio, superApp/mcp

**User story:** US-2

**Traces to:** FR-4 (US-2), AC-4.1

**Type:** unit

**Priority:** Must

**Preconditions:** Skill file present.

**Steps (Given / When / Then):**

1. Given every ```json block in the skill
2. When each is parsed
3. Then `mcpServers.superApp` uses command `superApp` (or `superApp-mcp`, or a `*/superApp` path) with args `["mcp"]` where applicable

**Expected result:** `test_skill_json_config_blocks_are_valid_and_use_stdio` passes.

**Evidence:** `tests/test_superapp_skill.py` — `test_skill_json_config_blocks_are_valid_and_use_stdio`

**Status:** Not run

---

## TC-US2-02: Absolute-path variant and restart requirement documented

**User story:** US-2

**Traces to:** FR-4 (US-2), AC-4.3, AC-4.4

**Type:** inspection

**Priority:** Must

**Preconditions:** Read `skills/superapp-mcp/SKILL.md` §2 only.

**Steps (Given / When / Then):**

1. Given `superApp` is not on the client's PATH
2. When §2 is read
3. Then an absolute-path registration variant is given and restarting the client after editing config is required

**Expected result:** Both the absolute-path example and the restart note are present.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` §2 against SRS AC-4.3, AC-4.4 (Phase B T1 checklist).

**Status:** Not run

---

## TC-US2-03: Claude shortcut documented, config locations deferred

**User story:** US-2

**Traces to:** FR-5 (US-2), AC-5.1, AC-5.2

**Type:** inspection

**Priority:** Must

**Preconditions:** Read `skills/superapp-mcp/SKILL.md` §2 only.

**Steps (Given / When / Then):**

1. Given a Claude Code client
2. When §2 is read
3. Then `claude mcp add superApp -- superApp mcp` is given and config-file locations are deferred to the client's docs

**Expected result:** Shortcut present; no client-specific file path is asserted as universal.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` §2 against SRS AC-5.1, AC-5.2 (Phase B T1 checklist).

**Status:** Not run

---

## US-3: Agent discovers the tools and picks the workflow

## TC-US3-01: Every server tool and parameter is documented

**User story:** US-3

**Traces to:** FR-7 (US-3), AC-7.1

**Type:** unit

**Priority:** Must

**Preconditions:** `src/mcp_server.py` and skill present.

**Steps (Given / When / Then):**

1. Given the AST-parsed tool set from `src/mcp_server.py`
2. When the drift-guard test runs
3. Then exactly 11 tools are found and every tool and parameter name appears in backticks in the skill

**Expected result:** `test_every_server_tool_and_parameter_is_documented` passes.

**Evidence:** `tests/test_superapp_skill.py` — `test_every_server_tool_and_parameter_is_documented`

**Status:** Not run

---

## TC-US3-02: Listing-unavailable fallback to the reference table

**User story:** US-3

**Traces to:** FR-6 (US-3), AC-6.1, AC-6.2

**Type:** inspection

**Priority:** Must

**Preconditions:** Read `skills/superapp-mcp/SKILL.md` §3 only.

**Steps (Given / When / Then):**

1. Given a client with no tool listing
2. When §3 is read
3. Then listing is instructed to confirm the set (mismatch = stale registration) and the §4 table is the fallback contract

**Expected result:** Both the confirm-set rule and the fallback rule are stated.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` §3 against SRS AC-6.1, AC-6.2 (Phase B T2 checklist).

**Status:** Not run

---

## TC-US3-03: Exact names and documented defaults, blocking vs background

**User story:** US-3

**Traces to:** FR-7 (US-3), AC-6.3, AC-7.2, AC-7.3

**Type:** inspection

**Priority:** Must

**Preconditions:** Read `skills/superapp-mcp/SKILL.md` §4 only.

**Steps (Given / When / Then):**

1. Given the §4 tool reference
2. When it is checked against SRS AC-7.2
3. Then blocking and background tools are separated, names are exact, and defaults include variations 3, gate `n` 7 (5–10), retention 90 days, suite default, and `mode` scripted

**Expected result:** All listed defaults present; no renamed or invented parameter.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` §4 against SRS AC-6.3, AC-7.2, AC-7.3 (Phase B T2 checklist).

**Status:** Not run

---

## US-4: Agent runs workflows correctly and reports evidence

## TC-US4-01: Analyze then generate chains on the schema file path

**User story:** US-4

**Traces to:** FR-8 (US-4), AC-8.1, AC-8.2

**Type:** inspection

**Priority:** Must

**Preconditions:** Read `skills/superapp-mcp/SKILL.md` §5 (W1, W2) only.

**Steps (Given / When / Then):**

1. Given an `analyze` result with an output directory
2. When W2 is followed
3. Then `generate` receives the `data/schemas.json` file path from that output, never inline JSON, and keeps the output link

**Expected result:** W1 and W2 present in order with the file-path rule stated.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` §5 against SRS AC-8.1, AC-8.2 (Phase B T3 checklist).

**Status:** Not run

---

## TC-US4-02: Full pipeline polls the exact job id, then judges from the report

**User story:** US-4

**Traces to:** FR-9 (US-4), FR-11 (US-4), AC-9.1, AC-9.2, AC-11.1, AC-11.2

**Type:** inspection

**Priority:** Must

**Preconditions:** Read `skills/superapp-mcp/SKILL.md` §5 (W3) only.

**Steps (Given / When / Then):**

1. Given a `run_pipeline_start` return
2. When W3 is followed
3. Then polling uses the exact returned id until `done`/`error`, `job_result` is fetched, and pass/fail is judged from `correlation_report`, not `stdout_tail` alone

**Expected result:** Start → poll → result sequence and report-judging rule present; no busy-poll, no duplicate job.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` §5 against SRS AC-9.1, AC-9.2, AC-11.1, AC-11.2 (Phase B T3 checklist).

**Status:** Not run

---

## TC-US4-03: Gate baseline first, then regression against the prior report

**User story:** US-4

**Traces to:** FR-12 (US-4), AC-8.3, AC-12.1, AC-12.2

**Type:** inspection

**Priority:** Must

**Preconditions:** Read `skills/superapp-mcp/SKILL.md` §5 (W4) only.

**Steps (Given / When / Then):**

1. Given a first gate run with no baseline
2. When W4 is followed
3. Then the first run establishes a baseline, later runs pass its `gate_report.json`, exit `0`/`1`/`2` mean pass/regression/infra, and `n` is 5–10 (default 7)

**Expected result:** Baseline-then-regression sequence and exit/`n` rules present.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` §5 against SRS AC-8.3, AC-12.1, AC-12.2 (Phase B T3 checklist).

**Status:** Not run

---

## TC-US4-04: Live analyze returns schemas in an isolated output

**User story:** US-4

**Traces to:** FR-8 (US-4), FR-10 (US-4), AC-10.1, AC-10.2

**Type:** e2e

**Priority:** Must

**Preconditions:** Server started (`superApp mcp` / live session), a local fixture source with a form, no explicit `output` passed.

**Steps (Given / When / Then):**

1. Given a local fixture source
2. When `analyze` is called with no `output`
3. Then `schemas` is non-null, `exit_code` is 0, and `output` is a fresh directory under `superApp_output/mcp-runs/`

**Expected result:** Schemas returned; isolated per-call output used; no other call's directory overwritten.

**Evidence:** Phase B T3 live demo record (server session output) + `tests/test_superapp_skill.py` — `test_skill_documents_install_register_and_polling` (isolated-output needle).

**Status:** Not run

---

## TC-US4-05: Agent mode checks container first; traces query before prune

**User story:** US-4

**Traces to:** FR-8 (US-4), AC-8.4

**Type:** inspection

**Priority:** Must

**Preconditions:** Read `skills/superapp-mcp/SKILL.md` §5 (W5, W6) only.

**Steps (Given / When / Then):**

1. Given an agent-mode request and a trace question
2. When W5 and W6 are read
3. Then W5 checks container status before starting and W6 queries before pruning (prune only on request)

**Expected result:** Status-first rule and query-before-prune rule both present.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` §5 against SRS AC-8.4 (Phase B T4 checklist).

**Status:** Not run

---

## US-5: Agent recovers from the common failures and stays safe

## TC-US5-01: Null result reads stdout_tail; unknown job id uses the exact id

**User story:** US-5

**Traces to:** FR-13 (US-5), FR-9 (US-4), AC-13.1, AC-13.2, AC-9.3

**Type:** inspection

**Priority:** Must

**Preconditions:** Read `skills/superapp-mcp/SKILL.md` §7 only.

**Steps (Given / When / Then):**

1. Given `schemas`/`test_data` is null and a job id returns `unknown job_id`
2. When §7 is consulted
3. Then the next steps are "read `stdout_tail`, check source first" and "exact id from the start call; restart if the server restarted"

**Expected result:** Error table covers at least five symptoms; both named next steps present.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` §7 against SRS AC-13.1, AC-13.2, AC-9.3 (Phase B T4 checklist).

**Status:** Not run

---

## TC-US5-02: Safety defaults — ask, do not invent, leave LLM defaults alone

**User story:** US-5

**Traces to:** FR-14 (US-5), AC-14.1, AC-14.2, AC-14.3

**Type:** inspection

**Priority:** Must

**Preconditions:** Read `skills/superapp-mcp/SKILL.md` §8 only.

**Steps (Given / When / Then):**

1. Given no target, source, or LLM settings supplied
2. When §8 is read
3. Then the agent asks for target/source, never invents URLs/ports/fields, leaves LLM settings at defaults, does not paste keys, and runs state-changing tools only when the workflow calls for them

**Expected result:** All four safety rules present.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` §8 against SRS AC-14.1–14.3 (Phase B T4 checklist).

**Status:** Not run

---

## TC-US5-03: CLI equivalents cover every tool group

**User story:** US-5

**Traces to:** FR-15 (US-5), AC-15.1

**Type:** inspection

**Priority:** Must

**Preconditions:** Read the Quick Reference section of `skills/superapp-mcp/SKILL.md`.

**Steps (Given / When / Then):**

1. Given an agent with only a shell
2. When the Quick Reference table is checked
3. Then analyze, generate, run, gate, traces, and OpenHands tools each have a blocking CLI equivalent

**Expected result:** All six groups mapped; no MCP-only gap.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` Quick Reference against SRS AC-15.1 (Phase B T4 checklist).

**Status:** Not run

---

## TC-US5-04: Gate exit 2 means infra — check tail and suite first

**User story:** US-5

**Traces to:** FR-13 (US-5), FR-12 (US-4), AC-13.1, AC-12.1

**Type:** inspection

**Priority:** Must

**Preconditions:** Read `skills/superapp-mcp/SKILL.md` §7 and W4 only.

**Steps (Given / When / Then):**

1. Given a gate run returning exit 2
2. When the agent recovers
3. Then it checks `stdout_tail` and the suite directory before retrying, treating 2 as infra, not regression

**Expected result:** Exit-2 next step and 0/1/2 interpretation present.

**Evidence:** Inspection of `skills/superapp-mcp/SKILL.md` §5/§7 against SRS AC-13.1, AC-12.1 (Phase B T4 checklist).

**Status:** Not run

---

## US-6: Maintainer keeps the skill truthful when the server changes

## TC-US6-01: New or renamed server tool fails the guard until documented

**User story:** US-6

**Traces to:** FR-16 (US-6), AC-16.1

**Type:** unit

**Priority:** Must

**Preconditions:** `tests/test_superapp_skill.py` green on the baseline.

**Steps (Given / When / Then):**

1. Given a dummy `@mcp.tool()` added to a copy of the server definition
2. When the drift-guard logic runs
3. Then the test fails naming the missing tool; restoring the server restores green

**Expected result:** `test_every_server_tool_and_parameter_is_documented` goes red then green; baseline count assertion (`len(tools) == 11`) is the first failure on add/remove.

**Evidence:** `tests/test_superapp_skill.py` — `test_every_server_tool_and_parameter_is_documented` (T2 dummy-tool exercise).

**Status:** Not run

---

## TC-US6-02: Config blocks valid and sections/placeholders enforced

**User story:** US-6

**Traces to:** FR-16 (US-6), AC-16.2, AC-16.3

**Type:** unit

**Priority:** Must

**Preconditions:** Skill file present.

**Steps (Given / When / Then):**

1. Given the skill file
2. When the guard tests run
3. Then JSON blocks parse and use stdio, install/register/polling and W1–W6 sections are present, and no placeholder token (TODO/TBD/Lorem/XXX) appears

**Expected result:** `test_skill_json_config_blocks_are_valid_and_use_stdio`, `test_skill_documents_install_register_and_polling`, `test_skill_documents_all_workflows_and_exit_codes`, and `test_skill_has_no_placeholders_and_readme_links_it` pass.

**Evidence:** `tests/test_superapp_skill.py` — the four named tests.

**Status:** Not run

---

## TC-US6-03: README links the skill

**User story:** US-6

**Traces to:** FR-17 (US-6), AC-17.1

**Type:** unit

**Priority:** Must

**Preconditions:** `README.md` and skill present.

**Steps (Given / When / Then):**

1. Given the README MCP section
2. When the link test runs
3. Then `skills/superapp-mcp/SKILL.md` is linked from `README.md`

**Expected result:** `test_skill_has_no_placeholders_and_readme_links_it` passes.

**Evidence:** `tests/test_superapp_skill.py` — `test_skill_has_no_placeholders_and_readme_links_it`

**Status:** Not run

---
