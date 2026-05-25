"""Tool registry. We check routing without importing agno (resolving the
hackernews factory would import agno; that path is covered by integration)."""

from __future__ import annotations

import pytest

from agentfile.errors import ToolError
from agentfile.spec import ToolSpec
from agentfile.tools import BUILTINS, resolve_tool


def test_hackernews_is_a_builtin():
    assert "hackernews" in BUILTINS


def test_unknown_tool_raises():
    with pytest.raises(ToolError) as e:
        resolve_tool(ToolSpec(name="not-a-real-tool"))
    assert "hackernews" in e.value.fix  # suggests the available built-ins


def test_mcp_tool_not_supported_yet():
    with pytest.raises(ToolError) as e:
        resolve_tool(ToolSpec(mcp="http://localhost:9000"))
    assert "MCP" in e.value.problem
