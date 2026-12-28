# ADR-022 — EYWA-418 gate ruling: KB-unavailable, un-pointed card, quorum

## Status

Accepted — ruled by Terry Zhou (2026-12-28), recorded on EYWA-420.

## Context

EYWA-418 (gate fidelity & trial traces, Phases 0–1) reached `in_review` on delivery
head `c246a08ffc8e0ad4ad1fb5a3193707aa8e30eb1b` (PR
https://github.com/terrygzhou/super-eval-test/pull/2). Evidence on that head was
green: QA: PASS, SECURITY SCAN: PASS, SAST SCAN: PASS; independently re-run by
the Enterprise Architect, `python3 -m pytest -q` → 108 passed (62 baseline + 46
new in `tests/test_eywa418.py`). OpenSpec traceability was complete: 40 ACs
(AC-1.1–AC-18.2) mapped to 41 TCs (TC-US1-01…TC-US8-04), all cited by
`tasks.md` tasks 1.1–7.2 and all 41 TCs covered by the 46 new tests.

The change itself was inside the low-risk envelope: no schema, auth/RBAC,
legal/brand/compliance, production-data, or new external dependency change;
local traces only, synthetic fixtures, trace backend deferred to Phase 2.

Two envelope conditions, however, could not be met for this revision:

- **KB unavailable.** The dt-kb helper (`/home/terry/.config/dt-kb/kbsearch.sh`)
  was permission-denied on both direct and `bash` invocation — the same
  condition as ADR-021 / EYWA-408 — so no KB citation could be gathered and
  approval on KB grounds was impossible.
- **Un-pointed card.** EYWA-418 carries no points property, so the ≤13-point
  envelope test cannot pass.

The Enterprise Architect therefore issued `EA REVIEW: ESCALATE (gate)` and
requested a ruling: sign off the envelope exception to let the gate advance
once CE approved, or hold for a KB/points fix first. Quorum was also
incomplete until CE voted.

## Decision

**Option (a): sign off the KB-unavailable / un-pointed envelope exception**
for this revision. CE's subsequent `CE REVIEW: APPROVED (gate)` on
`c246a08` completed quorum with EA's ESCALATE, and EYWA-418 advanced to
`done`.

## Decision scope

This revision of EYWA-418 only. It is not a permanent waiver of the KB or
points envelope rules: future gates still need a KB citation (or explicit
spec acceptance-criteria backing) and a points value, unless Terry signs off
the exception again. The precedent is ADR-021 (EYWA-408), where the identical
KB/points conditions were escalated and ruled the same way.

## Decision type

Type 2 (two-way door), team scope. Reversible at low cost — a later gate can
restore strict KB/points enforcement without rework — and the decision itself
carries no architecture, schema, or dependency consequence. It is a gate
process ruling, not a style choice.

## Considered options

- **(a) Sign off the exception** — chosen. Evidence was fully green and the
  change was low-risk; the missing KB citation and points value were
  environment/card facts, not quality gaps.
- **(b) Hold for a KB/points fix** — rejected for this revision. Would have
  stalled a finished, verified delivery on a helper-permission issue and a
  missing card property rather than on the work itself.

## Consequences

- EYWA-418 closed on `c246a08` with 40/40 ACs and 41/41 TCs evidenced.
- Future gates should fix the dt-kb permission and set points on the card
  *before* the gate, so the exception path is the exception, not the norm.
- If the KB stays unavailable, the EA gate should escalate early (as here)
  rather than approve without a citation.

## Addendum (EYWA-420, 2026-12-28)

Terry directed dt-kb to reference the digital-twins MCP instead of its
old backend. `tools/dt-kb/kbsearch.sh` (same CLI: `kbsearch.sh "<query>"
[limit]`) now posts `kb_search` to `http://127.0.0.1:8770/mcp` with the
adjacent `ea-svc-token` as a Bearer token; install notes are in
`tools/dt-kb/README.md`. The remaining follow-up from above is the
one-time install into `~/.config/dt-kb/` (mode 700, `nobody`-owned, so
agent runtimes can't write it directly) plus setting points on cards.
