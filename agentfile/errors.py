"""Typed, user-facing errors.

Every error a user can hit carries three things — problem, cause, fix — so the
CLI never dumps a raw traceback. This is load-bearing for the project's thesis:
a tool that's supposed to prove "no silent behaviour change" must itself fail
loudly and legibly. See the design doc, §A4 / DX 3.1.

    ┌─────────────┐   raise AgentfileError(problem, cause, fix)
    │  any layer  │ ─────────────────────────────────────────────▶ cli.py
    └─────────────┘                                                  │
                                                                     ▼
                                            render() → rich panel (problem/cause/fix)
                                                                     │
                                                                     ▼
                                                              exit code 1
"""

from __future__ import annotations


class AgentfileError(Exception):
    """Base class for every error the user is meant to see.

    Carries a remediation triad. `cli.py` renders these instead of a traceback.
    """

    def __init__(self, problem: str, cause: str, fix: str) -> None:
        self.problem = problem
        self.cause = cause
        self.fix = fix
        super().__init__(f"{problem} — {cause} Fix: {fix}")


class SpecError(AgentfileError):
    """The agent.yaml could not be read or did not satisfy the schema."""


class BackendError(AgentfileError):
    """A backend was requested that does not exist or cannot honour the spec."""


class CapabilityError(BackendError):
    """The spec uses a field the chosen backend cannot honour.

    Hard error by design: we NEVER silently drop or downgrade a field, because
    silent change is the exact failure this whole project exists to catch.
    """


class ToolError(AgentfileError):
    """A tool referenced by the spec could not be resolved."""


class DependencyError(AgentfileError):
    """An optional dependency (e.g. agno) needed for this command is missing."""


class ApiKeyError(AgentfileError):
    """A required API key is not set in the environment."""
