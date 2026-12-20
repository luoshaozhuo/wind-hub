"""Single current wind-hub CLI without legacy Repository/YAML publication commands."""

from __future__ import annotations

import shlex
import sys
from typing import Any

import typer
from typer import _click as click
from typer.core import TyperGroup

from cli.configuration_commands import configuration
from cli.deployment_commands import deployment
from cli.network_commands import net
from cli.rpc_commands import rpc
from cli.service_commands import services

app = typer.Typer(no_args_is_help=True, add_completion=False)
app.add_typer(rpc)
app.add_typer(net, name="net")
app.add_typer(configuration, name="config")
app.add_typer(services, name="service")
app.add_typer(deployment, name="deploy")


def _command_tree(command: click.Command) -> dict[str, Any]:
    """Use the registered Typer command tree as the sole completion source."""
    if not isinstance(command, TyperGroup):
        return {}
    context = click.Context(command)
    commands: dict[str, Any] = {}
    for name in command.list_commands(context):
        child = command.get_command(context, name)
        if child is not None:
            commands[name] = _command_tree(child)
    return commands


def _run_shell_command(line: str) -> bool:
    """Execute a shell input without subprocesses, shell expansion or a second parser."""
    try:
        args = shlex.split(line)
    except ValueError as exc:
        click.echo(f"Invalid input: {exc}", err=True)
        return True
    if not args:
        return True
    if args[0] in {"exit", "quit"}:
        if len(args) == 1:
            return False
        click.echo("Usage: exit", err=True)
        return True
    if args[0] == "help":
        args = [*args[1:], "--help"]
    try:
        exit_code = app(args=args, standalone_mode=False)
    except click.ClickException as exc:
        exc.show()
    except typer.Abort:
        click.echo("Aborted.", err=True)
    else:
        # standalone_mode=False 时 Exit 不外抛，只以退出码返回。
        if isinstance(exit_code, int) and exit_code:
            click.echo(f"Command exited with status {exit_code}", err=True)
    return True


def _interactive() -> None:
    """Run an in-memory-history REPL backed by the same Typer commands as batch CLI."""
    from prompt_toolkit import PromptSession
    from prompt_toolkit.completion import NestedCompleter

    command = typer.main.get_command(app)
    names = _command_tree(command)
    names.update({"help": names.copy(), "exit": None, "quit": None})
    session: PromptSession[str] = PromptSession(
        completer=NestedCompleter.from_nested_dict(names),
    )
    click.echo("wind-hub interactive CLI. Type help for commands; exit to quit.")
    while True:
        try:
            line = session.prompt("wind-hub> ")
        except KeyboardInterrupt:
            continue
        except EOFError:
            break
        if not _run_shell_command(line):
            break


def main() -> None:
    if len(sys.argv) == 1 and sys.stdin.isatty() and sys.stdout.isatty():
        _interactive()
    else:
        app()


if __name__ == "__main__":
    main()
