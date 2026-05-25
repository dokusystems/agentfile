"""The backend contract.

A backend turns an `AgentSpec` into something runnable on a specific framework
and produces a normalized `Trace`. Every backend declares its `capabilities()`
so the spec can be checked *before* instantiation — and any unsupported field is
a hard error, never a silent drop (design §A4).

```
AgentSpec ──check_capabilities──▶ Backend.build ──▶ native agent
                                  Backend.run   ──▶ Trace
```
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from ..errors import CapabilityError
from ..spec import AgentSpec, Trace


class Backend(ABC):
    """Base class every backend implements."""

    #: Stable registry key, e.g. "agno".
    name: str = "base"

    @abstractmethod
    def capabilities(self) -> set[str]:
        """The set of AgentSpec field names this backend can honour."""

    @abstractmethod
    def build(self, spec: AgentSpec) -> Any:
        """Construct the native agent object from the spec.

        Implementations MUST call `self.check_capabilities(spec)` first.
        """

    @abstractmethod
    def run(self, spec: AgentSpec, conversation: list[str]) -> Trace:
        """Run a (possibly multi-turn) conversation, returning a normalized Trace."""

    # ── shared helpers ──────────────────────────────────────────────────────

    def check_capabilities(self, spec: AgentSpec) -> None:
        """Hard-error if the spec uses a field this backend cannot honour.

        We surface the first unsupported field with the backend named, so the
        user knows exactly what to change. Silent downgrade is forbidden.
        """
        caps = self.capabilities()
        # Only flag fields the user actually set to a non-default, meaningful value.
        used = _meaningful_fields(spec)
        unsupported = used - caps
        if unsupported:
            field = sorted(unsupported)[0]
            raise CapabilityError(
                problem=f"Backend `{self.name}` cannot honour field `{field}`.",
                cause=f"`{field}` is set in the spec but `{self.name}` does not support it.",
                fix=f"Remove `{field}`, choose a backend that supports it, or use a "
                f"backend_options escape hatch (coming in a later version). "
                f"Run `agentctl capabilities --backend {self.name}` to see the supported set.",
            )


def _meaningful_fields(spec: AgentSpec) -> set[str]:
    """Field names the user meaningfully set (non-empty, non-default-ish)."""
    used: set[str] = {"version", "name", "model", "backend"}
    if spec.id:
        used.add("id")
    if spec.description:
        used.add("description")
    if spec.instructions:
        used.add("instructions")
    if spec.tools:
        used.add("tools")
    used.add("history")  # always present; backends are expected to support it
    if spec.db:
        used.add("db")
    used.add("add_datetime")
    used.add("markdown")
    return used
