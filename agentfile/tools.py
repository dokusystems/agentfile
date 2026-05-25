"""Built-in tool registry.

A spec references tools by a short registry key (`name: hackernews`). The key
maps to a factory that constructs the backend-native tool. v0.0.1 ships the
in-process built-ins only — the keyless ones that need no setup — which keeps
the getting-started path free of MCP/process management.

`mcp: <url|command>` is the portability escape hatch (design §A2) and is
deferred past v0.0.1: it is parsed and validated, but resolving it raises a
clear "coming soon" error rather than silently doing nothing.
"""

from __future__ import annotations

from typing import Any, Callable

from .errors import ToolError
from .spec import ToolSpec


def _hackernews() -> Any:
    # Lazy: importing agno only happens when a tool is actually resolved (run path).
    from agno.tools.hackernews import HackerNewsTools  # type: ignore

    return HackerNewsTools()


# key -> factory. Add a built-in by adding a row here.
BUILTINS: dict[str, Callable[[], Any]] = {
    "hackernews": _hackernews,
}


def resolve_tool(tool: ToolSpec) -> Any:
    """Resolve a ToolSpec to a backend-native tool instance."""
    if tool.mcp is not None:
        raise ToolError(
            problem=f"MCP tools are not supported yet (got `mcp: {tool.mcp}`).",
            cause="The MCP escape hatch ships in a later version; v0.0.1 has built-in tools only.",
            fix=f"Use a built-in tool instead: {', '.join(sorted(BUILTINS))}.",
        )
    if tool.name not in BUILTINS:
        raise ToolError(
            problem=f"Unknown tool: `{tool.name}`.",
            cause="No built-in tool is registered under that name.",
            fix=f"Use one of the built-in tools: {', '.join(sorted(BUILTINS))}.",
        )
    return BUILTINS[tool.name]()
