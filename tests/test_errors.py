"""Every typed error must carry a problem/cause/fix triad (design DX 3.1)."""

from __future__ import annotations

import pytest

from agentfile.errors import (
    AgentfileError,
    ApiKeyError,
    BackendError,
    CapabilityError,
    DependencyError,
    SpecError,
    ToolError,
)

ALL_ERRORS = [
    AgentfileError,
    SpecError,
    BackendError,
    CapabilityError,
    ToolError,
    DependencyError,
    ApiKeyError,
]


@pytest.mark.parametrize("cls", ALL_ERRORS)
def test_error_carries_triad(cls):
    e = cls(problem="P", cause="C", fix="F")
    assert e.problem == "P"
    assert e.cause == "C"
    assert e.fix == "F"
    # The fix line is non-empty — a trust tool that says "inconclusive" without
    # a remediation trains users to ignore it.
    assert e.fix
    # str includes all three so logs are legible too.
    assert "P" in str(e) and "C" in str(e) and "F" in str(e)


def test_capability_is_a_backend_error():
    assert issubclass(CapabilityError, BackendError)
    assert issubclass(BackendError, AgentfileError)
