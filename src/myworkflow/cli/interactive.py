from __future__ import annotations

import shlex
from typing import List

import click
from click.exceptions import ClickException
from rich.console import Console
from rich.prompt import Prompt
from rich.table import Table
from typer.main import get_command

from .main import app

console = Console()


SLASH_COMMANDS = [
    ("/help", "Show available slash commands"),
    ("/task", "Run task subcommands, e.g., /task list"),
    ("/workflow", "Run workflow subcommands, e.g., /workflow git-log"),
    ("/events", "Run events subcommands"),
    ("/interpret", "Invoke interpret command manually"),
    ("/exit", "Exit the interactive shell"),
]


def _render_slash_help() -> None:
    table = Table(show_header=False, box=None)
    for name, desc in SLASH_COMMANDS:
        table.add_row(click.style(name, fg="cyan", bold=True), desc)
    console.print(table)


def run_interactive(enhanced: bool = False) -> None:
    """Launch a lightweight interactive shell for MyWorkflow."""

    # 如果启用增强模式，调用增强版本
    if enhanced:
        try:
            from .enhanced_interactive import run_enhanced_interactive
            run_enhanced_interactive()
            return
        except ImportError as e:
            console.print(f"[yellow]增强模式依赖未安装，使用标准模式: {e}[/yellow]")
            console.print("[dim]请确保已安装: rich, prompt-toolkit[/dim]")

    click_command = get_command(app)

    console.print(
        "[bold cyan]MyWorkflow[/bold cyan] interactive shell. "
        "输入 Typer 子命令，如 `task list`、`workflow git-log --output logs/git.log`。"
    )
    console.print("输入 `exit` 或 `quit` 退出。\n")

    while True:
        try:
            raw = Prompt.ask("[bold cyan]mw[/bold cyan]")
        except (KeyboardInterrupt, EOFError):
            console.print("\n再见 👋")
            break

        if not raw.strip():
            continue

        command_str = raw.strip()
        if command_str in {"exit", "quit"}:
            console.print("再见 👋")
            break
        if command_str in {"help", "?"}:
            console.print(
                "示例：`task list`、`task run echo -p text=你好`、"
                "`workflow run echo shell --parameters workflow.json`"
            )
            continue

        try:
            args: List[str] = shlex.split(command_str)
        except ValueError as exc:  # malformed quotes etc.
            console.print(f"[red]解析指令失败：{exc}[/red]")
            continue

        if command_str.startswith("/"):
            slash_body = command_str[1:]
            if not slash_body:
                _render_slash_help()
                continue
            if slash_body == "help":
                _render_slash_help()
                continue
            if slash_body in {"exit", "quit"}:
                console.print("再见 👋")
                break
            try:
                slash_args = shlex.split(slash_body)
            except ValueError as exc:
                console.print(f"[red]解析指令失败：{exc}[/red]")
                continue
            try:
                click_command.main(args=slash_args, prog_name="mw", standalone_mode=False)
            except ClickException as exc:
                exc.show()
            except SystemExit as exc:
                if exc.code not in (0, None):
                    console.print(f"[red]命令以状态码 {exc.code} 退出[/red]")
            except Exception as exc:  # noqa: BLE001
                console.print(f"[red]错误：{exc}[/red]")
            continue

        # Treat as natural language instruction
        try:
            click_command.main(
                args=["interpret", command_str, "--execute", "--auto-confirm"],
                prog_name="mw",
                standalone_mode=False,
            )
        except ClickException as exc:
            exc.show()
        except SystemExit as exc:
            if exc.code not in (0, None):
                console.print(f"[red]命令以状态码 {exc.code} 退出[/red]")
        except Exception as exc:  # noqa: BLE001
                console.print(f"[red]错误：{exc}[/red]")
