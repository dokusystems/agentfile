# agentfile

Define an AI agent in YAML, run it on a real framework. v0.0.1 runs on
[Agno](https://docs.agno.com); the spec is built to run the *same* `agent.yaml`
on more backends, and (the north star) to **prove a backend swap didn't silently
change your agent's behaviour**.

```yaml
# agent.yaml
name: Tech News Agent
description: Surfaces and summarizes trending tech stories from Hacker News.
model: claude-sonnet-4-6
instructions:
  - Use Hacker News tools to find relevant stories.
  - Summarize crisply and link the source.
tools:
  - name: hackernews
backend: agno
```

## Quickstart (three commands)

```bash
pip install agentfile-cli[agno]            # PyPI package is `agentfile-cli`; import + CLI stay `agentfile`/`agentctl`
export ANTHROPIC_API_KEY=sk-ant-...        # get one at console.anthropic.com
agentctl init                              # writes agent.yaml
agentctl run agent.yaml "What's trending on HN today?"
```

`init` drops a runnable spec so you never start from a blank file. A `.env` in the
working directory is picked up automatically.

## Commands

| Command | What it does |
|---|---|
| `agentctl init [path] [-t template]` | Write a runnable starter `agent.yaml`. |
| `agentctl validate <file>` | Parse + capability-check a spec. No API calls, no cost. |
| `agentctl capabilities [-b backend]` | Show the spec fields a backend supports. |
| `agentctl run <file> [message]` | Run one turn and print the response. |
| `agentctl serve <file>` | Boot the agent as an AgentOS FastAPI server (Agno only). |
| `agentctl version` | Print the version. |

## Why YAML (and why this one)

"Agents in YAML" already exists. The reason this one is worth using: it never
**silently** changes your agent. Unknown fields are rejected (no quiet typos);
a field a backend can't honour is a hard error naming the field and backend (no
quiet downgrade); anything that looks like an API key in the spec is rejected
(secrets belong in the environment). The execution record (`Trace`) is normalized
and multi-turn, so a future `agentctl diff` can compare runs across backends and
tell you whether a swap is actually safe.

## Install

```bash
pip install agentfile-cli          # spec + validate + init (no heavy deps)
pip install agentfile-cli[agno]    # + the Agno backend (run / serve)
```

`validate` and `init` work with the base install. `run` and `serve` need the
`[agno]` extra.

## Status

v0.0.1 — Agno backend, `run`/`serve`/`validate`/`init`/`capabilities`. On the
roadmap (see the design): a LangGraph backend, the `agentctl diff` behaviour-
equivalence harness, and MCP tools.

## License

MIT.
