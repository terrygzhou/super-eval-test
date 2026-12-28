# dt-kb — now backed by the digital-twins MCP

`kbsearch.sh` is the helper the EA gate uses for KB grounding
(`multica` gate protocol rule 2: 2–4 targeted searches, cite ≥1 precedent).
As of EYWA-420 it no longer depends on its old backend: it posts the
digital-twins MCP `kb_search` tool, so every search is owner-scoped,
tenant-scoped and role-gated exactly as an agent calling the MCP directly.

## What changed

| | Before | Now |
|---|---|---|
| Backend | previous KB endpoint (see EYWA-408 / ADR-021, ADR-022) | digital-twins MCP, `POST http://127.0.0.1:8770/mcp`, `{"tool": "kb_search", "args": {"query": …, "limit": …}}` |
| Auth | adjacent `ea-svc-token` | same file, sent as `Authorization: Bearer <token>` |
| CLI | `kbsearch.sh "<query>" [limit]` | unchanged — default limit 5, max 100 |

Output is unchanged in spirit: one block per hit — `[score] source_url`
followed by the hit text. Failures (401/403, `qdrant_unavailable`, …)
print the server's `code: message` on stderr and exit non-zero, so the
gate's retry-once-then-ESCALATE rule still works.

## Install (one-time, Terry's machine)

The live copy lives at `~/.config/dt-kb/` (mode 700, `nobody`-owned), which
agent runtimes (uid 1500) can't write directly — so ship this version in
and install it once:

```bash
cp tools/dt-kb/kbsearch.sh ~/.config/dt-kb/kbsearch.sh
chmod 755 ~/.config/dt-kb ~/.config/dt-kb/kbsearch.sh
chmod a+r ~/.config/dt-kb/ea-svc-token   # keep the existing token; only readable now
```

Prerequisite: the MCP server is running — `digital-twins serve-mcp --http`
(listens on `127.0.0.1:8770`, per `digital-twins/config.example.yml`
`mcp.port`). The `ea-svc-token` must be a current personal / per-tenant
service token for that server (mint with `digital-twins token create`
or `digital-twins tenant service-token create`).

## Env overrides

| Var | Default |
|---|---|
| `DT_KB_MCP_URL` | `http://127.0.0.1:8770/mcp` |
| `DT_KB_TOKEN` | adjacent `ea-svc-token` file (then `DT_MCP_TOKEN`) |

## Verify

```bash
~/.config/dt-kb/kbsearch.sh "EYWA-408 gate ruling" 3   # expect hit blocks, exit 0
~/.config/dt-kb/kbsearch.sh "anything" 1                # without a token: 401 line, exit 1
python3 -m pytest tests/test_dt_kb_kbsearch.py -q       # stub-MCP wire-format tests
```
