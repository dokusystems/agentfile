"""CLI behaviour via Typer's test runner. No agno, no network.

`run`/`serve` need agno + a key; in the test env neither is present, so we
assert they fail *cleanly* (exit 1, no crash) rather than asserting a real run.
"""

from __future__ import annotations

from typer.testing import CliRunner

from agentfile.cli import app

runner = CliRunner()


def test_version():
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert "agentfile" in result.output


def test_init_then_validate(tmp_path):
    dest = tmp_path / "agent.yaml"
    r1 = runner.invoke(app, ["init", str(dest)])
    assert r1.exit_code == 0, r1.output
    assert dest.exists()

    r2 = runner.invoke(app, ["validate", str(dest)])
    assert r2.exit_code == 0, r2.output


def test_init_refuses_overwrite_without_force(tmp_path):
    dest = tmp_path / "agent.yaml"
    dest.write_text("name: existing\nmodel: m\n")
    result = runner.invoke(app, ["init", str(dest)])
    assert result.exit_code == 1


def test_init_unknown_template(tmp_path):
    result = runner.invoke(app, ["init", str(tmp_path / "a.yaml"), "--template", "nope"])
    assert result.exit_code == 1


def test_validate_missing_file():
    result = runner.invoke(app, ["validate", "/nonexistent/agent.yaml"])
    assert result.exit_code == 1


def test_validate_bad_spec(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("name: A\nmodel: m\nunknown_field: oops\n")
    result = runner.invoke(app, ["validate", str(p)])
    assert result.exit_code == 1


def test_capabilities():
    result = runner.invoke(app, ["capabilities"])
    assert result.exit_code == 0
    assert "model" in result.output


def test_capabilities_unknown_backend():
    result = runner.invoke(app, ["capabilities", "--backend", "nope"])
    assert result.exit_code == 1


def test_run_without_agno_or_key_fails_cleanly(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    dest = tmp_path / "agent.yaml"
    runner.invoke(app, ["init", str(dest)])
    result = runner.invoke(app, ["run", str(dest), "hello"])
    # No agno installed and/or no key -> exit 1, but no uncaught crash.
    assert result.exit_code == 1
