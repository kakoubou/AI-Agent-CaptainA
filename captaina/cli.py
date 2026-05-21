import typer
from rich.console import Console

app = typer.Typer(
    name="captaina",
    help="CaptainA — Local AI Agent",
    add_completion=False,
    invoke_without_command=True,
)
console = Console()


@app.callback(invoke_without_command=True)
def default(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        from captaina.chat import run_chat
        run_chat()


@app.command()
def run(
    task: str = typer.Argument(..., help="Task to execute"),
):
    """Execute a single task and exit."""
    from captaina.agent import Agent
    from captaina import server
    server.start()
    try:
        Agent().run(task)
    finally:
        server.stop()


@app.command()
def chat():
    """Start interactive chat mode (default behavior)."""
    from captaina.chat import run_chat
    run_chat()
