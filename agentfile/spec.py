"""The agent spec: Pydantic models for `agent.yaml`, plus the normalized
execution `Trace` that every backend emits.

Two families live here:

1. **Input spec** (`AgentSpec` and friends) — what the user writes in YAML.
   Strict: unknown fields are rejected (no silent typos), and anything that
   looks like an API key is rejected (secrets belong in env, not the spec).

2. **Execution trace** (`Trace`, `TurnTrace`, `ToolCall`) — the *normalized*
   record every backend produces from a run. This is the comparison currency
   the future `agentctl diff` harness compares across backends. It is
   **multi-turn from day one** (design §A1, C2): a single-turn record could not
   represent the memory/control-flow divergence the project exists to catch, and
   the reference agent uses conversation history.

```
agent.yaml ──load_spec──▶ AgentSpec ──Backend.build──▶ native agent
                                     ──Backend.run────▶ Trace  (the diff currency)
                                                         └─ turns[] ─ tool_calls[] + output
```
"""

from __future__ import annotations

import re
from enum import Enum
from pathlib import Path
from typing import Any

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from .errors import SpecError

# Current spec schema version. Bumping the *spec* format (not the package) bumps
# this; backends can branch on it. Every aspiring standard needs a version field.
SPEC_VERSION = "0.1"

# Heuristic: reject values that look like secrets so a key never lands in a spec
# that gets committed or shared. Covers Anthropic, OpenAI, and generic "sk-" keys.
_SECRET_RE = re.compile(r"(sk-ant-|sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16})")


def _reject_secrets(value: Any) -> None:
    """Raise if any string anywhere in `value` looks like an API key."""
    if isinstance(value, str):
        if _SECRET_RE.search(value):
            raise ValueError(
                "value looks like an API key — secrets must come from the "
                "environment (e.g. ANTHROPIC_API_KEY), never the spec file"
            )
    elif isinstance(value, dict):
        for v in value.values():
            _reject_secrets(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            _reject_secrets(v)


class _Strict(BaseModel):
    """Base for input models: forbid unknown fields so typos fail loudly."""

    model_config = ConfigDict(extra="forbid")


class ModelSpec(_Strict):
    """Which LLM to run. `provider` is inferred from the id when omitted."""

    id: str
    provider: str = "anthropic"
    # Some models reject a non-default temperature (e.g. extended-thinking modes),
    # so it is opt-in and only sent to backends that advertise the capability.
    temperature: float | None = None

    @field_validator("id")
    @classmethod
    def _infer_provider_hint(cls, v: str) -> str:
        return v


class HistorySpec(_Strict):
    """Conversation memory. Maps to Agno's add_history_to_context/num_history_runs."""

    enabled: bool = True
    num_runs: int = 3


class DbSpec(_Strict):
    """Session/memory persistence. v0.0.1 supports SQLite only."""

    kind: str = "sqlite"
    path: str = "tmp/agentfile.db"


class ToolSpec(_Strict):
    """A tool the agent may call.

    Exactly one of `name` (a built-in registry key) or `mcp` (an MCP server —
    the portability escape hatch, deferred past v0.0.1) must be set.
    """

    name: str | None = None
    mcp: str | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> "ToolSpec":
        # model_validator (not field_validator): must run even when a field is
        # absent, so an empty `{}` tool is rejected too.
        if bool(self.name) == bool(self.mcp):
            raise ValueError("a tool needs exactly one of `name` or `mcp`")
        return self


class AgentSpec(_Strict):
    """A declarative agent. The fields are reconciled against the reference
    Agno agent (agno-os/main.py) so the v0.0.1 example reproduces it faithfully.
    """

    version: str = SPEC_VERSION
    name: str
    id: str | None = None
    description: str | None = None
    model: ModelSpec
    instructions: str | list[str] | None = None
    tools: list[ToolSpec] = Field(default_factory=list)
    history: HistorySpec = Field(default_factory=HistorySpec)
    db: DbSpec | None = None
    add_datetime: bool = True
    markdown: bool = True
    backend: str = "agno"

    @field_validator("model", mode="before")
    @classmethod
    def _model_shorthand(cls, v: Any) -> Any:
        # Allow `model: claude-sonnet-4-6` as shorthand for {id: ...}.
        if isinstance(v, str):
            return {"id": v}
        return v

    @field_validator("name", "id", "description", "instructions", "db")
    @classmethod
    def _no_secrets(cls, v: Any) -> Any:
        _reject_secrets(v)
        return v

    def effective_id(self) -> str:
        """The agent id, defaulting to a slug of the name when unset."""
        if self.id:
            return self.id
        return re.sub(r"[^a-z0-9]+", "-", self.name.lower()).strip("-") or "agent"


# ── Execution trace (the comparison currency for `diff`) ────────────────────


class StopReason(str, Enum):
    """Why a turn stopped, normalized across frameworks."""

    END = "end"
    MAX_ITERATIONS = "max_iterations"
    ERROR = "error"
    UNKNOWN = "unknown"


class ToolCall(BaseModel):
    """One tool invocation: the name and the (canonicalized) arguments."""

    name: str
    args: dict[str, Any] = Field(default_factory=dict)


class TurnTrace(BaseModel):
    """What the agent did on one conversation turn."""

    input: str
    tool_calls: list[ToolCall] = Field(default_factory=list)
    output: str = ""


class Trace(BaseModel):
    """Normalized, multi-turn record of a run. Every backend produces this; the
    future `diff` harness compares only `Trace`, never native run objects.
    """

    turns: list[TurnTrace] = Field(default_factory=list)
    stop_reason: StopReason = StopReason.UNKNOWN
    raw_prompt: str | None = None


class TestCase(_Strict):
    """A golden case for the (deferred) diff harness: an input conversation and
    optional expectations. Defined now so the schema is forward-compatible.
    """

    name: str
    conversation: list[str]
    expect_tools: list[str] | None = None


def load_spec(path: str | Path) -> AgentSpec:
    """Read and validate an agent.yaml, raising a typed SpecError on any problem."""
    p = Path(path)
    if not p.exists():
        raise SpecError(
            problem=f"Spec file not found: {p}",
            cause="The path does not exist.",
            fix="Run `agentctl init` to create one, or check the path.",
        )
    try:
        raw = yaml.safe_load(p.read_text())
    except yaml.YAMLError as e:
        raise SpecError(
            problem=f"Could not parse YAML in {p}",
            cause=f"The file is not valid YAML: {e}",
            fix="Fix the YAML syntax. Indentation and colons are the usual culprits.",
        ) from e
    if not isinstance(raw, dict):
        raise SpecError(
            problem=f"Spec in {p} is not a mapping",
            cause="The top level of an agent.yaml must be key: value pairs.",
            fix="Start the file with `name:` and `model:` keys.",
        )
    try:
        return AgentSpec.model_validate(raw)
    except ValidationError as e:
        raise SpecError(
            problem=f"Spec in {p} failed validation",
            cause=_summarize_validation(e),
            fix="Correct the fields above. Run `agentctl capabilities` to see what a backend supports.",
        ) from e


def _summarize_validation(e: ValidationError) -> str:
    parts = []
    for err in e.errors():
        loc = ".".join(str(x) for x in err["loc"]) or "(root)"
        parts.append(f"{loc}: {err['msg']}")
    return "; ".join(parts)
