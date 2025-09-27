from __future__ import annotations

import shlex
from typing import List

import click
from click.exceptions import ClickException
from rich.console import Console
from rich.prompt import Prompt
from typer.main import get_command

from .main import app

console = Console()


def run_interactive() -> None:
    """Launch a lightweight interactive shell for MyWorkflow."""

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

        try:
            click_command.main(args=args, prog_name="mw", standalone_mode=False)
        except ClickException as exc:
            exc.show()
        except SystemExit as exc:
            if exc.code not in (0, None):
                console.print(f"[red]命令以状态码 {exc.code} 退出[/red]")
        except Exception as exc:  # noqa: BLE001
            console.print(f"[red]错误：{exc}[/red]")
