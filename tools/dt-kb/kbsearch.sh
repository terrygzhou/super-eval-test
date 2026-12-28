#!/usr/bin/env bash
# kbsearch.sh — search Terry's decision corpus via the digital-twins MCP.
#
# Usage: kbsearch.sh "<query>" [limit]
#   limit defaults to 5 (digital-twins kb_search default), max 100.
#
# This replaces the previous backend: the single source of truth is now
# the digital-twins MCP server (http://127.0.0.1:8770/mcp, tool
# `kb_search`), so searches stay owner-scoped, tenant-scoped and
# role-gated exactly as when an agent calls the MCP directly.
#
# Config (env, all optional):
#   DT_KB_MCP_URL  MCP endpoint (default http://127.0.0.1:8770/mcp)
#   DT_KB_TOKEN    Bearer token (default: read adjacent ./ea-svc-token)
#   DT_MCP_TOKEN   fallback Bearer token, if DT_KB_TOKEN is unset
#
# Install: copy this file to ~/.config/dt-kb/kbsearch.sh (next to the
# existing ea-svc-token) and chmod 755 it. See tools/dt-kb/README.md.
set -euo pipefail

if [ $# -lt 1 ] || [ -z "${1:-}" ]; then
  echo "usage: kbsearch.sh \"<query>\" [limit]" >&2
  exit 2
fi

QUERY=$1
LIMIT=${2:-5}
# kb_search clamps to 1..100 server-side; keep the wire value sane too.
case "$LIMIT" in
  ''|*[!0-9]*) LIMIT=5 ;;
esac
[ "$LIMIT" -lt 1 ] && LIMIT=1
[ "$LIMIT" -gt 100 ] && LIMIT=100

URL="${DT_KB_MCP_URL:-http://127.0.0.1:8770/mcp}"
TOKEN="${DT_KB_TOKEN:-${DT_MCP_TOKEN:-}}"
if [ -z "$TOKEN" ]; then
  # Token lives beside this script (install location: ~/.config/dt-kb/).
  TOKEN_FILE="$(dirname "$(readlink -f "$0")")/ea-svc-token"
  if [ -r "$TOKEN_FILE" ]; then
    TOKEN="$(tr -d '[:space:]' < "$TOKEN_FILE")"
  fi
fi
if [ -z "$TOKEN" ]; then
  echo "kbsearch: no token — set DT_KB_TOKEN or keep ea-svc-token next to kbsearch.sh" >&2
  exit 1
fi

# Build the request body with python3 (query may contain quotes/newlines).
BODY="$(QUERY="$QUERY" LIMIT="$LIMIT" python3 - <<'PY'
import json, os
print(json.dumps({
    "tool": "kb_search",
    "args": {
        "query": os.environ["QUERY"],
        "limit": int(os.environ["LIMIT"]),
        "agent_kind": "dt-kb",
    },
}))
PY
)"

RESPONSE="$(curl -sS -m 60 -X POST "$URL" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "$BODY")"

# Print hits as: score + source_url, then the text. Non-ok responses
# (401/403, qdrant_unavailable, ...) go to stderr with a non-zero exit,
# so gate callers can still apply their retry-once-then-ESCALATE rule.
RESPONSE="$RESPONSE" python3 - <<'PY'
import json, os, sys
try:
    data = json.loads(os.environ["RESPONSE"])
except json.JSONDecodeError:
    print(f"kbsearch: non-JSON response: {os.environ['RESPONSE'][:200]}", file=sys.stderr)
    sys.exit(1)
if not data.get("ok", False):
    err = data.get("error") or {}
    print(f"kbsearch: {err.get('code', 'error')}: {err.get('message', '')}".rstrip(), file=sys.stderr)
    if err.get("remediation"):
        print(f"kbsearch: {err['remediation']}", file=sys.stderr)
    sys.exit(1)
for hit in data.get("results") or []:
    print(f"[{hit.get('score', '?')}] {hit.get('source_url') or hit.get('source') or ''}")
    text = (hit.get("text") or "").strip()
    if text:
        print(text)
        print()
PY
