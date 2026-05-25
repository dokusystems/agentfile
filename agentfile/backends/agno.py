"""Agno backend: lower an AgentSpec onto an `agno.agent.Agent`.

This is the v0.0.1 reference backend. The reference target is the deployed
sample at agno-os/main.py; `build()` reproduces that object graph from YAML.

agno is an OPTIONAL dependency. Importing this module never imports agno —
the import is lazy, inside the methods that need it — so `agentfile`, the spec
parser, `validate`, and `init` all work with zero heavy deps. Only `run`/`serve`
require `pip install 'agentfile[agno]'`.

```
AgentSpec ──build──▶ agno.Agent(model=Claude(...), tools=[...], db=SqliteDb(...))
          ──run────▶ agent.run(text) ──normalize──▶ Trace
```
"""

from __future__ import annotations

from typing import Any

from ..errors import ApiKeyError, DependencyError
from ..spec import AgentSpec, StopReason, ToolCall, Trace, TurnTrace
from ..tools import resolve_tool
from .base import Backend


def _import_agno() -> Any:
    """Import agno lazily, raising a clean typed error if it is missing."""
    try:
        import agno  # noqa: F401

        return agno
    except ImportError as e:
        raise DependencyError(
            problem="The Agno backend needs the `agno` package, which is not installed.",
            cause="`run` and `serve` build a real Agno agent; that requires agno + a model SDK.",
            fix="Install it: pip install 'agentfile[agno]'  (or `pip install agno anthropic`).",
        ) from e


class AgnoBackend(Backend):
    name = "agno"

    def capabilities(self) -> set[str]:
        # The v0.0.1 portable subset that maps cleanly onto Agno.
        return {
            "version",
            "name",
            "id",
            "description",
            "model",
            "instructions",
            "tools",
            "history",
            "db",
            "add_datetime",
            "markdown",
            "backend",
        }

    def build(self, spec: AgentSpec) -> Any:
        """Construct an `agno.agent.Agent` from the spec.

        Pure mapping logic — this is the part covered by unit tests (with a
        faked agno module). No network, no API key required to build.
        """
        self.check_capabilities(spec)
        agno = _import_agno()
        from agno.agent import Agent  # type: ignore

        model = self._build_model(spec)
        db = self._build_db(spec)
        tools = [resolve_tool(t) for t in spec.tools]

        kwargs: dict[str, Any] = {
            "name": spec.name,
            "id": spec.effective_id(),
            "model": model,
            "add_history_to_context": spec.history.enabled,
            "num_history_runs": spec.history.num_runs,
            "add_datetime_to_context": spec.add_datetime,
            "markdown": spec.markdown,
        }
        if spec.description is not None:
            kwargs["description"] = spec.description
        if spec.instructions is not None:
            kwargs["instructions"] = spec.instructions
        if tools:
            kwargs["tools"] = tools
        if db is not None:
            kwargs["db"] = db

        return Agent(**kwargs)

    def run(self, spec: AgentSpec, conversation: list[str]) -> Trace:
        """Run each message in `conversation` through the agent, building a Trace.

        Integration path: hits the model. Requires agno + a configured key.
        """
        import os

        if spec.model.provider == "anthropic" and not os.getenv("ANTHROPIC_API_KEY"):
            raise ApiKeyError(
                problem="ANTHROPIC_API_KEY is not set.",
                cause="The Agno backend calls Claude, which needs an API key in the environment.",
                fix="Get a key at https://console.anthropic.com and `export ANTHROPIC_API_KEY=sk-ant-...` "
                "(a .env in the working directory is also picked up if present).",
            )
        agent = self.build(spec)
        turns: list[TurnTrace] = []
        stop = StopReason.END
        try:
            for message in conversation:
                response = agent.run(message)
                turns.append(
                    TurnTrace(
                        input=message,
                        tool_calls=_extract_tool_calls(response),
                        output=_extract_output(response),
                    )
                )
        except Exception as e:  # noqa: BLE001 - surfaced into the trace, not swallowed
            stop = StopReason.ERROR
            turns.append(TurnTrace(input="<error>", output=f"{type(e).__name__}: {e}"))
        return Trace(turns=turns, stop_reason=stop)

    def serve(self, spec: AgentSpec) -> Any:
        """Boot an AgentOS FastAPI app for this agent (Agno-only capability)."""
        _import_agno()
        from agno.os import AgentOS  # type: ignore

        agent = self.build(spec)
        return AgentOS(description=spec.description or spec.name, agents=[agent])

    # ── mapping helpers ─────────────────────────────────────────────────────

    def _build_model(self, spec: AgentSpec) -> Any:
        if spec.model.provider != "anthropic":
            from ..errors import CapabilityError

            raise CapabilityError(
                problem=f"Provider `{spec.model.provider}` is not supported in v0.0.1.",
                cause="The Agno backend only wires the Anthropic (Claude) model so far.",
                fix="Use `provider: anthropic` (the default) with a Claude model id.",
            )
        from agno.models.anthropic import Claude  # type: ignore

        if spec.model.temperature is not None:
            return Claude(id=spec.model.id, temperature=spec.model.temperature)
        return Claude(id=spec.model.id)

    def _build_db(self, spec: AgentSpec) -> Any:
        if spec.db is None:
            return None
        if spec.db.kind != "sqlite":
            from ..errors import CapabilityError

            raise CapabilityError(
                problem=f"db kind `{spec.db.kind}` is not supported in v0.0.1.",
                cause="The Agno backend only wires SQLite persistence so far.",
                fix="Use `db: { kind: sqlite, path: ... }` or omit `db`.",
            )
        from agno.db.sqlite import SqliteDb  # type: ignore

        return SqliteDb(db_file=spec.db.path)


def _extract_output(response: Any) -> str:
    """Pull the text content out of an Agno RunResponse, defensively."""
    content = getattr(response, "content", None)
    if content is not None:
        return str(content)
    return str(response)


def _extract_tool_calls(response: Any) -> list[ToolCall]:
    """Best-effort extraction of tool calls from a RunResponse across agno versions."""
    calls: list[ToolCall] = []
    raw = getattr(response, "tools", None) or getattr(response, "tool_calls", None) or []
    for item in raw:
        name = (
            getattr(item, "tool_name", None)
            or getattr(item, "name", None)
            or (item.get("name") if isinstance(item, dict) else None)
        )
        args = (
            getattr(item, "tool_args", None)
            or getattr(item, "args", None)
            or (item.get("args") if isinstance(item, dict) else None)
            or {}
        )
        if name:
            calls.append(ToolCall(name=str(name), args=dict(args) if isinstance(args, dict) else {}))
    return calls
