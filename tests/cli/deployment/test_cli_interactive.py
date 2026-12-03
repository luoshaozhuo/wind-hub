"""Interactive CLI commands and single-command CLI share one Typer registry."""

from __future__ import annotations

from typer import _click as click
from typer.core import TyperGroup
import pytest
import typer
from typer.testing import CliRunner

from cli import main as cli_main

pytestmark = [pytest.mark.module, pytest.mark.functional]


def test_single_command_help_is_available() -> None:
    result = CliRunner().invoke(cli_main.app, ["config", "update", "--help"])
    assert result.exit_code == 0
    assert "--request" in result.output


def test_interactive_help_shows_registered_commands(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli_main._run_shell_command("help") is True
    output = capsys.readouterr().out
    assert "config" in output
    assert "deploy" in output
    assert "service" in output


def test_interactive_nested_help_uses_real_parameter_schema(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli_main._run_shell_command("help config update") is True
    assert "--request" in capsys.readouterr().out


def test_interactive_invalid_command_does_not_exit(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli_main._run_shell_command("invalid-command") is True
    assert "No such command" in capsys.readouterr().err


@pytest.mark.parametrize("text", ["exit", "quit"])
def test_interactive_exit(text: str) -> None:
    assert cli_main._run_shell_command(text) is False


def test_interactive_malformed_quote_does_not_execute(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli_main._run_shell_command('config "invalid') is True
    assert "Invalid input" in capsys.readouterr().err


def test_interactive_completion_comes_from_registered_commands() -> None:
    command = typer.main.get_command(cli_main.app)
    assert isinstance(command, TyperGroup)
    tree = cli_main._command_tree(command)
    assert "config" in tree and "deploy" in tree and "service" in tree
    assert isinstance(tree["config"], dict)
    assert "update" in tree["config"]
