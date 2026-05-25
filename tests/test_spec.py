"""Spec parsing + validation. Pure, no agno, no network."""

from __future__ import annotations

import pytest

from agentfile.errors import SpecError
from agentfile.spec import AgentSpec, SPEC_VERSION, load_spec


def test_valid_minimal_spec():
    spec = AgentSpec.model_validate({"name": "A", "model": {"id": "claude-sonnet-4-6"}})
    assert spec.name == "A"
    assert spec.model.id == "claude-sonnet-4-6"
    assert spec.model.provider == "anthropic"
    assert spec.version == SPEC_VERSION
    assert spec.history.enabled is True
    assert spec.history.num_runs == 3
    assert spec.backend == "agno"


def test_model_string_shorthand():
    spec = AgentSpec.model_validate({"name": "A", "model": "claude-haiku-4-5"})
    assert spec.model.id == "claude-haiku-4-5"
    assert spec.model.provider == "anthropic"


def test_instructions_list_and_str():
    s1 = AgentSpec.model_validate({"name": "A", "model": "m", "instructions": ["one", "two"]})
    assert s1.instructions == ["one", "two"]
    s2 = AgentSpec.model_validate({"name": "A", "model": "m", "instructions": "be brief"})
    assert s2.instructions == "be brief"


def test_unknown_field_rejected():
    # Typos must fail loudly — extra="forbid".
    with pytest.raises(Exception):
        AgentSpec.model_validate({"name": "A", "model": "m", "instrctions": "typo"})


def test_secret_shaped_value_rejected():
    with pytest.raises(Exception):
        AgentSpec.model_validate(
            {"name": "A", "model": "m", "description": "key is sk-ant-abc123def456ghi789"}
        )


def test_effective_id_slugifies_name():
    spec = AgentSpec.model_validate({"name": "Tech News Agent", "model": "m"})
    assert spec.effective_id() == "tech-news-agent"
    spec2 = AgentSpec.model_validate({"name": "X", "id": "custom", "model": "m"})
    assert spec2.effective_id() == "custom"


def test_tool_needs_exactly_one_of_name_or_mcp():
    # both set -> invalid
    with pytest.raises(Exception):
        AgentSpec.model_validate(
            {"name": "A", "model": "m", "tools": [{"name": "x", "mcp": "y"}]}
        )
    # neither set -> invalid
    with pytest.raises(Exception):
        AgentSpec.model_validate({"name": "A", "model": "m", "tools": [{}]})
    # one set -> ok
    spec = AgentSpec.model_validate({"name": "A", "model": "m", "tools": [{"name": "hackernews"}]})
    assert spec.tools[0].name == "hackernews"


def test_load_spec_roundtrip(tmp_path):
    p = tmp_path / "agent.yaml"
    p.write_text("name: A\nmodel: claude-sonnet-4-6\nbackend: agno\n")
    spec = load_spec(p)
    assert spec.name == "A"


def test_load_spec_missing_file(tmp_path):
    with pytest.raises(SpecError) as e:
        load_spec(tmp_path / "nope.yaml")
    assert "not found" in e.value.problem.lower()


def test_load_spec_bad_yaml(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("name: A\n  bad: : indentation\n")
    with pytest.raises(SpecError):
        load_spec(p)


def test_load_spec_not_a_mapping(tmp_path):
    p = tmp_path / "list.yaml"
    p.write_text("- just\n- a\n- list\n")
    with pytest.raises(SpecError):
        load_spec(p)
