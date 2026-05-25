# Changelog

All notable changes to agentfile are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com).

## [0.0.1] - 2026-05-25

First release: write an agent in YAML, run it on Agno.

### Added
- `AgentSpec` schema (Pydantic v2) for `agent.yaml`: model (with string
  shorthand), instructions, tools, history, db, datetime/markdown flags. Unknown
  fields are rejected; values that look like API keys are rejected.
- Normalized, multi-turn execution `Trace` (`turns` → `tool_calls` + `output`),
  the comparison currency a future `diff` harness will use across backends.
- `Backend` protocol + registry with a capability gate that hard-errors on any
  field a backend can't honour (never a silent drop).
- Agno backend: lowers a spec to an `agno.agent.Agent`, reproducing the
  `agno-os/main.py` reference agent from YAML. `agno` is an optional extra, so
  the spec, `validate`, and `init` work with zero heavy dependencies.
- Built-in tool registry (`hackernews`); `mcp:` parsed and reserved for a later
  release.
- `agentctl` CLI: `init`, `validate`, `capabilities`, `run`, `serve`, `version`.
  Every error renders as a problem/cause/fix panel — never a traceback. A local
  `.env` is auto-loaded.
- `agentctl init` ships a runnable HackerNews starter so hello-world is three
  commands.
- Test suite (pytest) covering spec validation, the capability gate, tool
  routing, CLI behaviour, and the Agno mapping (against a faked agno module — no
  network, no API key).
