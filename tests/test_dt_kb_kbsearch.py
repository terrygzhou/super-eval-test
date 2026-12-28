"""kbsearch.sh now talks to the digital-twins MCP (POST /mcp, kb_search).

Stub server stands in for http://127.0.0.1:8770/mcp so the wire format,
Bearer auth, limit plumbing and output rendering are verified without a
live digital-twins install or a real ea-svc-token.
"""

from __future__ import annotations

import json
import os
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "tools" / "dt-kb" / "kbsearch.sh"


@pytest.fixture
def stub_mcp():
    seen = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep pytest output clean
            pass

        def do_POST(self):
            seen["path"] = self.path
            seen["auth"] = self.headers.get("Authorization")
            seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if seen["auth"] != "Bearer test-token":
                payload = {"ok": False, "error": {"code": "unauthorized", "message": "authentication failed"}}
                self.send_response(401)
            else:
                payload = {
                    "ok": True,
                    "count": 1,
                    "results": [{
                        "score": 0.87,
                        "source_url": "https://example.test/adr-021",
                        "text": "Prior gate ruling for EYWA-408.",
                    }],
                }
                self.send_response(200)
            body = json.dumps(payload).encode()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, seen
    finally:
        server.shutdown()
        server.server_close()


def _run(stub_mcp, *args, **env_extra):
    server, _ = stub_mcp
    env = {
        **os.environ,
        "DT_KB_MCP_URL": f"http://127.0.0.1:{server.server_address[1]}/mcp",
        "DT_KB_TOKEN": "test-token",
        **env_extra,
    }
    # Drop a real ea-svc-token if any leaked in via DT_MCP_TOKEN.
    env.pop("DT_MCP_TOKEN", None)
    return subprocess.run(
        ["bash", str(SCRIPT), *args],
        capture_output=True, text=True, env=env, timeout=30,
    )


def test_kbsearch_posts_kb_search_to_mcp_and_renders_hit(stub_mcp):
    result = _run(stub_mcp, "EYWA-408 gate ruling", "2")
    assert result.returncode == 0, result.stderr
    _, seen = stub_mcp
    assert seen["path"] == "/mcp"
    assert seen["auth"] == "Bearer test-token"
    assert seen["body"] == {
        "tool": "kb_search",
        "args": {"query": "EYWA-408 gate ruling", "limit": 2, "agent_kind": "dt-kb"},
    }
    assert "https://example.test/adr-021" in result.stdout
    assert "Prior gate ruling for EYWA-408." in result.stdout


def test_kbsearch_defaults_limit_to_5(stub_mcp):
    result = _run(stub_mcp, "gate")
    assert result.returncode == 0, result.stderr
    assert stub_mcp[1]["body"]["args"]["limit"] == 5


def test_kbsearch_missing_query_is_usage_error(stub_mcp):
    result = _run(stub_mcp)
    assert result.returncode == 2
    assert "usage:" in result.stderr
