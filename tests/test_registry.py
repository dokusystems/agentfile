"""Backend registry + capability gate. No agno import needed."""

from __future__ import annotations

import pytest

from agentfile.backends import get, names
from agentfile.backends.base import Backend
from agentfile.errors import BackendError, CapabilityError
from agentfile.spec import AgentSpec


def test_agno_backend_registered():
    b = get("agno")
    assert b.name == "agno"
    assert isinstance(b, Backend)
    assert "agno" in names()


def test_unknown_backend_raises():
    with pytest.raises(BackendError) as e:
        get("does-not-exist")
    assert "agno" in e.value.cause  # lists what's available


def test_capabilities_is_a_set():
    caps = get("agno").capabilities()
    assert isinstance(caps, set)
    assert {"name", "model", "tools", "history"} <= caps


def test_capability_gate_passes_supported_spec():
    spec = AgentSpec.model_validate(
        {"name": "A", "model": "claude-sonnet-4-6", "tools": [{"name": "hackernews"}]}
    )
    # Should not raise — every field maps onto Agno.
    get("agno").check_capabilities(spec)


class _Tiny(Backend):
    name = "tiny"

    def capabilities(self):
        return {"version", "name", "model", "backend", "history", "add_datetime", "markdown"}

    def build(self, spec):  # pragma: no cover - not exercised here
        self.check_capabilities(spec)

    def run(self, spec, conversation):  # pragma: no cover
        from agentfile.spec import Trace

        return Trace()


def test_capability_gate_hard_errors_on_unsupported_field():
    spec = AgentSpec.model_validate(
        {"name": "A", "model": "m", "tools": [{"name": "hackernews"}]}
    )
    # _Tiny does not support `tools` -> hard error naming the field + backend.
    with pytest.raises(CapabilityError) as e:
        _Tiny().check_capabilities(spec)
    assert "tools" in e.value.problem
    assert "tiny" in e.value.problem
