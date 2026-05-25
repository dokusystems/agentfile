"""AgnoBackend mapping — exercised against a FAKE agno module so the valuable
spec->Agent mapping logic is unit-tested without the real dependency or any
network call. The real-agno path is covered by the (skipped-by-default)
integration marker.
"""

from __future__ import annotations

import sys
import types

import pytest

from agentfile.backends.agno import AgnoBackend
from agentfile.spec import AgentSpec


@pytest.fixture
def fake_agno(monkeypatch):
    """Install a minimal fake `agno` package into sys.modules for the test."""

    class FakeResponse:
        def __init__(self, content, tools):
            self.content = content
            self.tools = tools

    class Agent:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def run(self, message):
            return FakeResponse(
                content=f"echo: {message}",
                tools=[{"name": "hackernews", "args": {"q": message}}],
            )

    class Claude:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class SqliteDb:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class HackerNewsTools:
        pass

    class AgentOS:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def get_app(self):
            return object()

    mods = {}

    def _mod(name, **attrs):
        m = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(m, k, v)
        mods[name] = m
        return m

    _mod("agno")
    _mod("agno.agent", Agent=Agent)
    _mod("agno.models")
    _mod("agno.models.anthropic", Claude=Claude)
    _mod("agno.db")
    _mod("agno.db.sqlite", SqliteDb=SqliteDb)
    _mod("agno.tools")
    _mod("agno.tools.hackernews", HackerNewsTools=HackerNewsTools)
    _mod("agno.os", AgentOS=AgentOS)

    for name, mod in mods.items():
        monkeypatch.setitem(sys.modules, name, mod)

    return {"Agent": Agent, "Claude": Claude, "SqliteDb": SqliteDb}


def test_build_maps_core_fields(fake_agno):
    spec = AgentSpec.model_validate(
        {
            "name": "Tech News Agent",
            "description": "Summarizes HN.",
            "model": "claude-sonnet-4-6",
            "instructions": ["a", "b"],
            "tools": [{"name": "hackernews"}],
            "history": {"enabled": True, "num_runs": 5},
            "add_datetime": True,
            "markdown": True,
        }
    )
    agent = AgnoBackend().build(spec)
    kw = agent.kwargs
    assert kw["name"] == "Tech News Agent"
    assert kw["id"] == "tech-news-agent"
    assert kw["description"] == "Summarizes HN."
    assert kw["instructions"] == ["a", "b"]
    assert kw["add_history_to_context"] is True
    assert kw["num_history_runs"] == 5
    assert kw["add_datetime_to_context"] is True
    assert kw["markdown"] is True
    assert isinstance(kw["model"], fake_agno["Claude"])
    assert kw["model"].kwargs["id"] == "claude-sonnet-4-6"
    assert len(kw["tools"]) == 1


def test_build_omits_optional_fields_when_unset(fake_agno):
    spec = AgentSpec.model_validate({"name": "A", "model": "m"})
    agent = AgnoBackend().build(spec)
    assert "description" not in agent.kwargs
    assert "instructions" not in agent.kwargs
    assert "tools" not in agent.kwargs
    assert "db" not in agent.kwargs


def test_build_wires_sqlite_db(fake_agno):
    spec = AgentSpec.model_validate(
        {"name": "A", "model": "m", "db": {"kind": "sqlite", "path": "tmp/x.db"}}
    )
    agent = AgnoBackend().build(spec)
    assert agent.kwargs["db"].kwargs["db_file"] == "tmp/x.db"


def test_build_passes_temperature_only_when_set(fake_agno):
    no_temp = AgnoBackend().build(AgentSpec.model_validate({"name": "A", "model": "m"}))
    assert "temperature" not in no_temp.kwargs["model"].kwargs
    with_temp = AgnoBackend().build(
        AgentSpec.model_validate({"name": "A", "model": {"id": "m", "temperature": 0.2}})
    )
    assert with_temp.kwargs["model"].kwargs["temperature"] == 0.2


def test_run_builds_a_multiturn_trace(fake_agno, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    spec = AgentSpec.model_validate(
        {"name": "A", "model": "m", "tools": [{"name": "hackernews"}]}
    )
    trace = AgnoBackend().run(spec, ["hello", "again"])
    assert trace.stop_reason.value == "end"
    assert len(trace.turns) == 2
    assert trace.turns[0].input == "hello"
    assert trace.turns[0].output == "echo: hello"
    assert trace.turns[0].tool_calls[0].name == "hackernews"
    assert trace.turns[0].tool_calls[0].args == {"q": "hello"}


def test_run_without_api_key_raises_clean_error(fake_agno, monkeypatch):
    from agentfile.errors import ApiKeyError

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    spec = AgentSpec.model_validate({"name": "A", "model": "m"})
    with pytest.raises(ApiKeyError) as e:
        AgnoBackend().run(spec, ["hi"])
    assert "ANTHROPIC_API_KEY" in e.value.problem
