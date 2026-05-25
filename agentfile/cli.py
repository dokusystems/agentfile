"""`agentctl` — the command-line entry point.

Commands:
    agentctl init [path]          write a runnable starter agent.yaml
    agentctl validate <file>      parse + capability-check a spec (no API calls)
    agentctl capabilities         show what a backend supports
    agentctl run <file>           run a turn on the chosen backend
    agentctl serve <file>         boot the agent as an AgentOS server (Agno only)
    agentctl version              print the version

Every AgentfileError is rendered as a problem/cause/fix panel — never a traceback.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from . import __version__
from .backends import get as get_backend
from .backends import names as backend_names
from .errors import AgentfileError
from .spec import load_spec

app = typer.Typer(
    name="agentctl",
    help="Define AI agents in YAML and run them on existing frameworks.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()
err_console = Console(stderr=True)

_TEMPLATE_DIR = Path(__file__).parent / "templates"


def _fail(e: AgentfileError) -> None:
    """Render a typed error as a panel and exit 1 — no traceback."""
    body = f"[bold]{e.problem}[/bold]\n\n[dim]Why:[/dim] {e.cause}\n[dim]Fix:[/dim] {e.fix}"
    err_console.print(Panel(body, title="agentctl error", border_style="red"))
    raise typer.Exit(code=1)


def _load_dotenv() -> None:
    """Minimal .env loader (KEY=VALUE per line) so first-run key setup is easy.

    Deliberately dependency-free; only sets vars that are not already in the env.
    """
    env_path = Path(".env")
    if not env_path.exists():
        return
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip("'\"")
        os.environ.setdefault(key, value)


@app.command()
def version() -> None:
    """Print the agentfile version."""
    console.print(f"agentfile {__version__}")


@app.command()
def init(
    path: str = typer.Argument("agent.yaml", help="Where to write the spec."),
    template: str = typer.Option("hackernews", "--template", "-t", help="Starter template."),
    force: bool = typer.Option(False, "--force", help="Overwrite an existing file."),
) -> None:
    """Write a runnable starter agent.yaml so hello-world is three commands."""
    src = _TEMPLATE_DIR / f"{template}.yaml"
    if not src.exists():
        available = ", ".join(sorted(p.stem for p in _TEMPLATE_DIR.glob("*.yaml")))
        err_console.print(
            Panel(
                f"[bold]Unknown template: {template}[/bold]\n\n[dim]Available:[/dim] {available}",
                title="agentctl error",
                border_style="red",
            )
        )
        raise typer.Exit(code=1)
    dest = Path(path)
    if dest.exists() and not force:
        err_console.print(
            Panel(
                f"[bold]{dest} already exists.[/bold]\n\n[dim]Fix:[/dim] pass --force to overwrite, "
                "or choose another path.",
                title="agentctl error",
                border_style="red",
            )
        )
        raise typer.Exit(code=1)
    dest.write_text(src.read_text())
    console.print(f"[green]✓[/green] Wrote {dest}")
    console.print("Next: [bold]agentctl validate " + str(dest) + "[/bold], then [bold]agentctl run " + str(dest) + "[/bold].")


@app.command()
def validate(file: str = typer.Argument(..., help="Path to the agent.yaml.")) -> None:
    """Parse and capability-check a spec. No API calls, no cost."""
    try:
        spec = load_spec(file)
        backend = get_backend(spec.backend)
        backend.check_capabilities(spec)
    except AgentfileError as e:
        _fail(e)

    table = Table(title=f"✓ valid — {spec.name}", show_header=False, border_style="green")
    table.add_row("backend", spec.backend)
    table.add_row("model", f"{spec.model.id} ({spec.model.provider})")
    table.add_row("tools", ", ".join(t.name or f"mcp:{t.mcp}" for t in spec.tools) or "(none)")
    table.add_row("history", f"enabled={spec.history.enabled}, num_runs={spec.history.num_runs}")
    table.add_row("db", f"{spec.db.kind}:{spec.db.path}" if spec.db else "(none — ephemeral)")
    table.add_row("add_datetime", str(spec.add_datetime))
    table.add_row("markdown", str(spec.markdown))
    console.print(table)


@app.command()
def capabilities(
    backend: str = typer.Option("agno", "--backend", "-b", help="Backend to inspect."),
) -> None:
    """Show the spec fields a backend can honour."""
    try:
        b = get_backend(backend)
    except AgentfileError as e:
        _fail(e)
    table = Table(title=f"backend `{backend}` supports", show_header=False)
    for field in sorted(b.capabilities()):
        table.add_row(field)
    console.print(table)


@app.command()
def run(
    file: str = typer.Argument(..., help="Path to the agent.yaml."),
    message: Optional[str] = typer.Argument(None, help="The message to send. Reads stdin if omitted."),
    backend: Optional[str] = typer.Option(None, "--backend", "-b", help="Override the spec's backend."),
) -> None:
    """Run one turn against the agent and print the response."""
    _load_dotenv()
    try:
        spec = load_spec(file)
        if backend:
            spec.backend = backend
        b = get_backend(spec.backend)
        text = message if message is not None else _read_stdin()
        if not text:
            console.print("[dim]No message given. Pass one as an argument or pipe via stdin.[/dim]")
            raise typer.Exit(code=1)
        with console.status(f"[dim]running on {spec.backend} ({spec.model.id})...[/dim]"):
            trace = b.run(spec, [text])
    except AgentfileError as e:
        _fail(e)

    last = trace.turns[-1] if trace.turns else None
    if last and last.tool_calls:
        console.print("[dim]tool calls:[/dim] " + ", ".join(tc.name for tc in last.tool_calls))
    console.print(Panel(last.output if last else "(no output)", title=spec.name, border_style="cyan"))
    if trace.stop_reason.value == "error":
        raise typer.Exit(code=1)


@app.command()
def serve(
    file: str = typer.Argument(..., help="Path to the agent.yaml."),
    host: str = typer.Option("0.0.0.0", "--host"),
    port: int = typer.Option(8000, "--port"),
) -> None:
    """Boot the agent as an AgentOS FastAPI server (Agno backend only)."""
    _load_dotenv()
    try:
        spec = load_spec(file)
        b = get_backend(spec.backend)
        serve_fn = getattr(b, "serve", None)
        if serve_fn is None:
            from .errors import CapabilityError

            _fail(
                CapabilityError(
                    problem=f"Backend `{spec.backend}` cannot serve.",
                    cause="`serve` boots an AgentOS server, which only the Agno backend provides.",
                    fix="Use `backend: agno`, or use `agentctl run` for a one-shot turn.",
                )
            )
        agent_os = serve_fn(spec)
    except AgentfileError as e:
        _fail(e)
    app_obj = agent_os.get_app()
    import uvicorn  # type: ignore

    uvicorn.run(app_obj, host=host, port=port)


def _read_stdin() -> str:
    import sys

    if sys.stdin.isatty():
        return ""
    return sys.stdin.read().strip()


if __name__ == "__main__":
    app()
