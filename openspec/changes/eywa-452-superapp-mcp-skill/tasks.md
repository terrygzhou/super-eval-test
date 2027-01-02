# EYWA-452 — Phase B task plan (superapp-mcp skill)

Derived from `design.md` and the SRS. Owner for all tasks: Chief Engineer
(BUILD). The baseline is already delivered (`0b8684e`), so each task is a
verify-and-fix cycle: run the named evidence, fix the skill (never the
server) if it disagrees, and only touch `src/mcp_server.py` if Terry's
approval changes scope. TC IDs from `test-cases.md`; AC IDs from the SRS.
No task changes the CLI flag surface, the gate exit contract, or the
11-tool set unless approved.

## T1 — Validate layout; verify frontmatter, install, registration

- **Title:** `openspec validate eywa-452-superapp-mcp-skill` (or record
  layout delta); verify `skills/superapp-mcp/SKILL.md` §1–§2 against
  SRS AC-1.1, AC-2.1–2.3, AC-3.1, AC-4.1–4.4, AC-5.1, AC-5.2.
- **Done when:** validate passes or delta recorded; install order
  (prerequisites → repo → venv → editable install → verify → reinstall
  after pull) and conditional optional deps confirmed; generic JSON,
  no-args equivalent, absolute-path variant, restart note, Claude
  shortcut, and deferred config locations all present.
- **Dependencies:** Terry's SRS approval (Q1–Q4).
- **Test expectation:** `test_skill_exists_and_frontmatter_is_triggerable`,
  `test_skill_json_config_blocks_are_valid_and_use_stdio` green.
- **TC IDs:** TC-US1-01, TC-US1-02, TC-US1-03, TC-US2-01, TC-US2-02, TC-US2-03
- **Owner:** Chief Engineer

## T2 — Drift guard and tool reference verification

- **Title:** Verify the AST guard against `src/mcp_server.py`; exercise
  it with a dummy tool; confirm live `list_tools()` returns exactly
  the 11 documented tools.
- **Done when:** `tests/test_superapp_skill.py` green (6 tests); adding
  a dummy tool fails the guard and removing it restores green; §4
  reference separates blocking/background, names are exact, and
  AC-7.2 defaults (variations 3, `n` 7, retention 90, suite default,
  `mode` scripted) are all present.
- **Dependencies:** T1.
- **Test expectation:** `test_every_server_tool_and_parameter_is_documented`
  green; live demo record kept for the verify comment.
- **TC IDs:** TC-US3-01, TC-US3-02, TC-US3-03, TC-US6-01, TC-US6-02
- **Owner:** Chief Engineer

## T3 — Workflow verification (W1–W4)

- **Title:** Verify W1–W4 in `skills/superapp-mcp/SKILL.md` §5; run the
  live W1 `analyze` demo against a local fixture.
- **Done when:** W2 passes the schema file path (not inline JSON);
  W3 polls the exact job id then judges from `correlation_report`;
  W4 establishes a baseline then regression-checks with exit 0/1/2
  and `n` 5–10; the W1 demo returns non-null `schemas` in a fresh
  `superApp_output/mcp-runs/` directory.
- **Dependencies:** T2.
- **Test expectation:** `test_skill_documents_all_workflows_and_exit_codes`
  green; live demo recorded.
- **TC IDs:** TC-US4-01, TC-US4-02, TC-US4-03, TC-US4-04
- **Owner:** Chief Engineer

## T4 — Agent mode, traces, errors, safety, CLI fallback verification

- **Title:** Verify W5/W6, §7 error table, §8 safety, and the CLI
  Quick Reference against the SRS.
- **Done when:** W5 checks container status first; W6 queries before
  pruning (prune on request only); §7 covers ≥5 symptoms with the
  null → `stdout_tail` and exit-2 next steps; safety defaults
  (ask, no invented values, LLM defaults, state-changing on request)
  and all six CLI groups present.
- **Dependencies:** T3.
- **Test expectation:** Inspection checklist only; no new tests.
- **TC IDs:** TC-US4-05, TC-US5-01, TC-US5-02, TC-US5-03, TC-US5-04
- **Owner:** Chief Engineer

## T5 — Full suite, README link, handoff evidence

- **Title:** Full `pytest`; re-state the baseline from the merged head;
  confirm README link; write the verify record.
- **Done when:** Full suite green (pre-existing `defusedxml` failure
  noted if still present, as at `0b8684e`); AC-17.1 checked; verify
  comment records test counts and the live W1 demo. The skill is then
  ready for the in_review gate.
- **Dependencies:** T1–T4.
- **Test expectation:** Full suite; `test_skill_has_no_placeholders_and_readme_links_it` green.
- **TC IDs:** TC-US6-03, TC-US4-02 (evidence)
- **Owner:** Chief Engineer
