"""The superapp-mcp skill must stay in sync with src/mcp_server.py.

The skill is the contract external agents read before calling any tool:
if a tool or parameter is added/renamed in the server, the skill must
document it — these tests fail until it does.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "superapp-mcp" / "SKILL.md"
SERVER = ROOT / "src" / "mcp_server.py"


def _skill_text() -> str:
    return SKILL.read_text(encoding="utf-8")


def _frontmatter(text: str) -> str:
    assert text.startswith("---\n"), "skill needs YAML frontmatter"
    end = text.index("\n---\n", 4)
    return text[4:end]


def _tools() -> dict[str, list[str]]:
    """{tool name: [parameter names]} for every @mcp.tool() in mcp_server.py."""
    tree = ast.parse(SERVER.read_text(encoding="utf-8"))
    tools = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef):
            continue
        if any(
            isinstance(d, ast.Call)
            and isinstance(d.func, ast.Attribute)
            and d.func.attr == "tool"
            for d in node.decorator_list
        ):
            args = node.args
            params = [a.arg for a in args.posonlyargs + args.args]
            params += [a.arg for a in args.kwonlyargs]
            tools[node.name] = params
    return tools


def test_skill_exists_and_frontmatter_is_triggerable():
    text = _skill_text()
    fm = _frontmatter(text)
    assert re.search(r"^name:\s*superapp-mcp\s*$", fm, re.M)
    desc = re.search(r"^description:\s*(.+)$", fm, re.M)
    assert desc, "frontmatter needs a description (the trigger)"
    # Description body (folded block) must name the tools a user might ask for.
    assert "superApp" in fm and "MCP" in fm


def test_every_server_tool_and_parameter_is_documented():
    tools = _tools()
    assert len(tools) == 11, f"expected 11 tools, found {sorted(tools)}"
    text = _skill_text()
    for name, params in tools.items():
        assert re.search(rf"`{name}`", text), f"tool {name} missing from skill"
        for param in params:
            assert re.search(rf"`{param}`", text), (
                f"parameter {param} of {name} missing from skill"
            )


def test_skill_documents_install_register_and_polling():
    text = _skill_text()
    for needle in (
        "git clone https://github.com/terrygzhou/super-eval-test",
        "pip install -e .",
        '"mcpServers"',
        '"command": "superApp"',
        '"args": ["mcp"]',
        "superApp-mcp",
        "job_status",
        "job_result",
        "unknown job_id",
        "superApp_output/mcp-runs",
    ):
        assert needle in text, f"skill missing: {needle}"


def test_skill_documents_all_workflows_and_exit_codes():
    text = _skill_text()
    for heading in (
        "## 5. Workflows",
        "W1", "W2", "W3", "W4", "W5", "W6",
        "`0` pass", "`1` regression", "`2` infra",
        "mode=\"agent\"",
        "5–10",
    ):
        assert heading in text, f"skill missing: {heading}"


def test_skill_json_config_blocks_are_valid_and_use_stdio():
    text = _skill_text()
    blocks = re.findall(r"```json\n(.*?)```", text, re.S)
    assert blocks, "skill needs at least one JSON client config example"
    for block in blocks:
        config = json.loads(block)
        server = config["mcpServers"]["superApp"]
        assert server["command"] in {"superApp", "superApp-mcp"} or server[
            "command"
        ].endswith("/superApp"), server["command"]
        if server["command"] != "superApp-mcp":
            assert server["args"] == ["mcp"]


def test_skill_has_no_placeholders_and_readme_links_it():
    text = _skill_text()
    for placeholder in ("TODO", "TBD", "Lorem", "<insert", "XXX"):
        assert placeholder not in text, f"placeholder left in skill: {placeholder}"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "skills/superapp-mcp/SKILL.md" in readme
