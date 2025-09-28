from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import click
from click.exceptions import ClickException
from rich.console import Console, Group
from rich.layout import Layout
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from rich.text import Text
from rich.style import Style
from rich.align import Align
from rich.columns import Columns
from typer.main import get_command
from prompt_toolkit import prompt
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.keys import Keys
from prompt_toolkit.shortcuts import clear
from prompt_toolkit.application import Application
from prompt_toolkit.layout.containers import Window, HSplit, VSplit
from prompt_toolkit.layout.layout import Layout
from prompt_toolkit.widgets import TextArea, Label
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.filters import Condition

from .main import app

console = Console()

# 命令分类和描述
COMMAND_CATEGORIES = {
    "Task Management": {
        "/task list": "列出所有可用的任务",
        "/task run <name>": "运行指定的任务",
        "/interpret <instruction>": "解析自然语言指令",
    },
    "Workflow Operations": {
        "/workflow run <tasks...>": "运行工作流序列",
        "/workflow git-log": "生成Git日志工作流",
    },
    "Event Handling": {
        "/events watch": "监听文件系统事件",
    },
    "System": {
        "/help": "显示帮助信息",
        "/exit": "退出交互式shell",
    }
}

# 可执行命令（无需额外参数）
EXECUTABLE_COMMANDS = {
    "/task list",
    "/events watch",
    "/help",
    "/exit"
}

class CommandCompleter(Completer):
    """命令自动补全器"""

    def __init__(self, commands: List[str]):
        self.commands = commands

    def get_completions(self, document, complete_event):
        text = document.text

        # 获取所有可用的命令
        all_commands = []
        for category, commands in COMMAND_CATEGORIES.items():
            all_commands.extend(commands.keys())

        # 过滤匹配的命令
        for command in all_commands:
            if command.startswith(text):
                yield Completion(
                    command,
                    start_position=-len(text),
                    display=command,
                    display_meta=COMMAND_CATEGORIES[self._get_category(command)][command]
                )

    def _get_category(self, command: str) -> str:
        """获取命令所属的分类"""
        for category, commands in COMMAND_CATEGORIES.items():
            if command in commands:
                return category
        return "System"

class InteractiveSelector:
    """交互式命令选择器"""

    def __init__(self):
        self.commands = []
        self.categories = {}
        self.selected_index = 0
        self._build_command_list()

    def _build_command_list(self) -> None:
        """构建命令列表"""
        for category, commands in COMMAND_CATEGORIES.items():
            for cmd, desc in commands.items():
                self.commands.append({
                    'command': cmd,
                    'description': desc,
                    'category': category,
                    'executable': cmd in EXECUTABLE_COMMANDS
                })
        self.categories = COMMAND_CATEGORIES

    def display_commands(self, filter_text: str = "") -> None:
        """显示命令列表"""
        console.clear()
        self._render_header()

        # 过滤命令
        filtered_commands = [
            cmd for cmd in self.commands
            if filter_text.lower() in cmd['command'].lower() or
               filter_text.lower() in cmd['description'].lower()
        ]

        if not filtered_commands:
            console.print("[yellow]未找到匹配的命令[/yellow]")
            return

        # 按分类分组显示
        current_category = ""
        for i, cmd_info in enumerate(filtered_commands):
            if cmd_info['category'] != current_category:
                current_category = cmd_info['category']
                console.print(f"\n[bold blue]{current_category}[/bold blue]")

            # 高亮选中的命令
            if i == self.selected_index:
                prefix = "▶ "
                style = "bold white on blue"
            else:
                prefix = "  "
                style = "white"

            executable_indicator = " ⚡" if cmd_info['executable'] else ""
            console.print(f"{prefix}[{style}]{cmd_info['command']}[/{style}]{executable_indicator}")
            console.print(f"  {cmd_info['description']}")

        console.print("\n[dim]↑↓ 选择 • Shift+Enter 填充 • Enter 执行 • Esc 取消[/dim]")

    def handle_key(self, key: str) -> Optional[str]:
        """处理键盘输入"""
        filtered_commands = self._get_filtered_commands()

        if key == "up":
            self.selected_index = max(0, self.selected_index - 1)
            return None
        elif key == "down":
            self.selected_index = min(len(filtered_commands) - 1, self.selected_index + 1)
            return None
        elif key == "enter":
            if filtered_commands and self.selected_index < len(filtered_commands):
                return filtered_commands[self.selected_index]['command']
        elif key == "shift_enter":
            if filtered_commands and self.selected_index < len(filtered_commands):
                return filtered_commands[self.selected_index]['command'] + " "
        elif key == "escape":
            return "cancel"

        return None

    def _get_filtered_commands(self, filter_text: str = "") -> List[Dict]:
        """获取过滤后的命令列表"""
        return [
            cmd for cmd in self.commands
            if filter_text.lower() in cmd['command'].lower() or
               filter_text.lower() in cmd['description'].lower()
        ]


def _render_welcome_banner() -> None:
    """渲染欢迎横幅"""
    # 创建标题文本
    title = Text()
    title.append("🚀 ", style="bold yellow")
    title.append("MyWorkflow", style="bold bright_cyan")
    title.append(" Interactive Shell", style="bold white")
    
    # 创建副标题
    subtitle = Text()
    subtitle.append("✨ ", style="bold yellow")
    subtitle.append("智能工作流自动化工具", style="bright_white")
    subtitle.append(" ✨", style="bold yellow")
    
    # 创建版本和状态信息
    status_info = Text()
    status_info.append("📋 ", style="bold green")
    status_info.append("Ready for automation", style="green")
    status_info.append(" | ", style="dim white")
    status_info.append("Type ", style="dim white")
    status_info.append("/help", style="bold cyan")
    status_info.append(" for commands", style="dim white")
    
    # 组合内容
    content = Group(
        Align.center(title),
        "",
        Align.center(subtitle),
        "",
        Align.center(status_info)
    )
    
    # 创建面板
    welcome_panel = Panel(
        content,
        border_style="bright_blue",
        padding=(1, 2),
        title="[bold bright_yellow]Welcome[/bold bright_yellow]",
        title_align="center",
        subtitle="[dim]Press Ctrl+C to exit[/dim]",
        subtitle_align="center"
    )
    
    console.print(welcome_panel)
    console.print()


def _render_header() -> None:
    """渲染头部信息"""
    header = Text()
    header.append("MyWorkflow", style="bold cyan")
    header.append(" - ", style="dim")
    header.append("智能工作流自动化", style="white")
    console.print(header)
    console.print()


def _render_status_bar() -> Panel:
    """渲染状态栏"""
    status_text = Text()
    status_text.append("💻 交互模式 ", style="green")
    status_text.append("• ", style="dim")
    status_text.append("输入 / 查看命令 ", style="yellow")
    status_text.append("• ", style="dim")
    status_text.append("自然语言直接执行", style="blue")

    return Panel(status_text, border_style="dim", padding=(0, 1))


def _render_help_panel() -> Panel:
    """渲染帮助面板"""
    help_content = Text()
    help_content.append("快速开始:\n", style="bold")
    help_content.append("• 输入 ", style="white")
    help_content.append("/", style="cyan bold")
    help_content.append(" 查看所有可用命令\n", style="white")
    help_content.append("• 输入 ", style="white")
    help_content.append("自然语言", style="green bold")
    help_content.append(" 直接执行，如: '列出所有任务'\n", style="white")
    help_content.append("• 使用 ", style="white")
    help_content.append("↑↓", style="cyan bold")
    help_content.append(" 键导航，", style="white")
    help_content.append("Enter", style="cyan bold")
    help_content.append(" 执行\n", style="white")
    help_content.append("• 输入 ", style="white")
    help_content.append("exit", style="red bold")
    help_content.append(" 或 ", style="white")
    help_content.append("quit", style="red bold")
    help_content.append(" 退出", style="white")

    return Panel(help_content, title="[bold]使用帮助[/bold]", border_style="blue", padding=(1, 2))


def _get_user_input_with_history(prompt_text: str, history: List[str]) -> str:
    """获取用户输入，支持历史记录"""
    try:
        # 使用readline如果可用
        if hasattr(sys, 'ps1'):  # 交互式环境
            import readline
            readline.clear_history()
            for item in history[-50:]:  # 最近50条
                readline.add_history(item)

        return Prompt.ask(prompt_text)
    except (KeyboardInterrupt, EOFError):
        return ""


def _show_command_table() -> None:
    """显示命令表格"""
    console.print("\n[bold cyan]可用命令:[/bold cyan]")

    for category, commands in COMMAND_CATEGORIES.items():
        console.print(f"\n[bold blue]{category}[/bold blue]")

        table = Table(show_header=False, box="rounded", padding=(0, 1))
        table.add_column("命令", style="cyan", width=25)
        table.add_column("描述", style="white")
        table.add_column("状态", style="dim", width=8)

        for cmd, desc in commands.items():
            status = "⚡ 直接" if cmd in EXECUTABLE_COMMANDS else "📝 参数"
            table.add_row(cmd, desc, status)

        console.print(table)

    console.print("\n[dim]提示: 输入命令后按Enter执行，或直接输入自然语言[/dim]")
    console.print()


def _simple_command_selector() -> Optional[str]:
    """简单的命令选择器"""
    _show_command_table()

    # 获取所有命令
    all_commands = []
    for category, commands in COMMAND_CATEGORIES.items():
        all_commands.extend(commands.keys())

    # 使用prompt_toolkit的自动补全
    completer = CommandCompleter(all_commands)

    try:
        selected = prompt(
            "选择命令 (输入命令或部分匹配): ",
            completer=completer,
            complete_while_typing=True
        )

        if selected.strip():
            return selected.strip()
        return None

    except (KeyboardInterrupt, EOFError):
        return None


class InteractiveCommandSelector:
    """交互式命令选择器，支持Tab填入，Enter执行"""

    def __init__(self):
        self.all_commands = []
        self.selected_index = 0
        self._build_command_list()
        self.show_selector = False

    def _build_command_list(self):
        """构建命令列表"""
        for category, commands in COMMAND_CATEGORIES.items():
            for cmd, desc in commands.items():
                self.all_commands.append({
                    'command': cmd,
                    'description': desc,
                    'category': category,
                    'executable': cmd in EXECUTABLE_COMMANDS
                })

    def get_command_with_interaction(self, current_text: str) -> Optional[str]:
        """获取用户选择的命令，支持交互式选择"""

        # 如果当前文本是 "/"，显示命令选择器
        if current_text == "/":
            self.show_selector = True
            self.selected_index = 0
            return self._interactive_select()

        # 如果正在输入斜杠命令，提供自动补全
        if current_text.startswith("/") and len(current_text) > 1:
            # 找到匹配的命令
            matches = []
            for cmd_info in self.all_commands:
                if cmd_info['command'].startswith(current_text):
                    matches.append(cmd_info)

            if matches:
                # 显示匹配的建议
                console.print("\n[dim]命令建议:[/dim]")
                for i, match in enumerate(matches[:5]):  # 最多显示5个
                    status = "⚡" if match['executable'] else "📝"
                    console.print(f"  {status} [cyan]{match['command']}[/cyan] - {match['description']}")

                # 如果有完全匹配，返回第一个
                if matches[0]['command'] == current_text:
                    return matches[0]['command']

        return current_text

    def _interactive_select(self) -> Optional[str]:
        """交互式命令选择"""
        console.print("\n[bold cyan]命令选择器 - 使用 ↑↓ 导航，Tab 填入，Enter 执行，Esc 取消[/bold cyan]")

        filtered_commands = self.all_commands.copy()
        filter_text = ""

        while True:
            # 清屏并显示当前状态
            console.clear()
            console.print("\n[bold cyan]命令选择器[/bold cyan]")

            # 显示过滤后的命令
            display_commands = [
                cmd for cmd in filtered_commands
                if not filter_text or filter_text.lower() in cmd['command'].lower() or
                   filter_text.lower() in cmd['description'].lower()
            ]

            if not display_commands:
                console.print("[yellow]未找到匹配的命令[/yellow]")
            else:
                # 按分类分组显示
                current_category = ""
                for i, cmd_info in enumerate(display_commands):
                    if cmd_info['category'] != current_category:
                        current_category = cmd_info['category']
                        console.print(f"\n[bold blue]{current_category}[/bold blue]")

                    # 高亮选中的命令
                    if i == self.selected_index:
                        prefix = "▶ "
                        style = "bold white on blue"
                    else:
                        prefix = "  "
                        style = "white"

                    executable_indicator = " ⚡" if cmd_info['executable'] else ""
                    console.print(f"{prefix}[{style}]{cmd_info['command']}[/{style}]{executable_indicator}")
                    console.print(f"  {cmd_info['description']}")

            console.print(f"\n[dim]过滤器: {filter_text or '无'} | ↑↓ 导航 | Tab 填入 | Enter 执行 | Esc 取消 | 输入字符过滤[/dim]")

            # 获取用户输入
            try:
                import termios, tty
                fd = sys.stdin.fileno()
                old_settings = termios.tcgetattr(fd)

                try:
                    tty.setraw(sys.stdin.fileno())
                    char = sys.stdin.read(1)

                    if char == '\x1b':  # ESC序列
                        char += sys.stdin.read(2)
                        if char == '\x1b[A':  # 上箭头
                            self.selected_index = max(0, self.selected_index - 1)
                        elif char == '\x1b[B':  # 下箭头
                            self.selected_index = min(len(display_commands) - 1, self.selected_index + 1)
                        elif char == '\x1b':  # ESC
                            return None
                    elif char == '\r':  # Enter
                        if display_commands and self.selected_index < len(display_commands):
                            return display_commands[self.selected_index]['command']
                    elif char == '\t':  # Tab
                        if display_commands and self.selected_index < len(display_commands):
                            return display_commands[self.selected_index]['command']
                    elif char == '\x7f':  # Backspace
                        filter_text = filter_text[:-1]
                        self.selected_index = 0
                    elif char.isprintable():
                        filter_text += char
                        self.selected_index = 0
                    elif char == '\x03':  # Ctrl+C
                        return None

                finally:
                    termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)

            except (ImportError, OSError):
                # 如果不支持终端控制，回退到简单输入
                console.print("\n[yellow]终端不支持高级交互，请输入命令:[/yellow]")
                result = Prompt.ask("命令")
                if result.strip():
                    return result.strip()
                return None


def run_enhanced_interactive() -> None:
    """运行增强版交互式shell"""

    click_command = get_command(app)
    history: List[str] = []
    command_selector = InteractiveCommandSelector()

    # 显示欢迎界面
    _render_welcome_banner()

    # 显示帮助面板
    console.print(_render_help_panel())
    console.print()

    console.print(_render_status_bar())
    console.print()

    # 获取所有可用命令
    all_commands = []
    for category, commands in COMMAND_CATEGORIES.items():
        all_commands.extend(commands.keys())

    # 创建自动补全器
    completer = CommandCompleter(all_commands)

    while True:
        try:
            # 使用prompt_toolkit获取输入，支持自动补全
            user_input = prompt(
                "[bold cyan]╭─[MyWorkflow][/bold cyan]\n[bold cyan]╰─➤[/bold cyan] ",
                completer=completer,
                complete_while_typing=True
            )

        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]再见 👋[/dim]")
            break

        if not user_input.strip():
            continue

        command_str = user_input.strip()

        # 处理特殊输入
        if command_str == "/":
            # 进入交互式命令选择模式
            selected_cmd = command_selector._interactive_select()
            if selected_cmd:
                # 填入命令，但不执行，让用户可以继续输入参数
                console.print(f"\n[dim]已选择命令: {selected_cmd}[/dim]")
                console.print(f"[dim]您可以继续输入参数，或直接按Enter执行[/dim]")
                # 重新提示输入，这次带着选中的命令
                try:
                    final_input = prompt(
                        f"[bold cyan]╭─[MyWorkflow][/bold cyan]\n[bold cyan]╰─➤[/bold cyan] {selected_cmd}",
                        default="",
                        completer=completer,
                        complete_while_typing=True
                    )
                    command_str = selected_cmd + (" " + final_input if final_input.strip() else "")
                except (KeyboardInterrupt, EOFError):
                    continue
            else:
                continue

        history.append(command_str)

        # 处理退出命令
        if command_str in {"exit", "quit"}:
            console.print("[dim]再见 👋[/dim]")
            break

        # 处理帮助命令
        if command_str in {"help", "?"}:
            console.print(_render_help_panel())
            continue

        # 解析命令
        try:
            args: List[str] = shlex.split(command_str)
        except ValueError as exc:
            console.print(f"[red]解析指令失败：{exc}[/red]")
            continue

        # 执行斜杠命令
        if command_str.startswith("/"):
            slash_body = command_str[1:]
            if slash_body in {"exit", "quit"}:
                console.print("[dim]再见 👋[/dim]")
                break
            if slash_body == "help":
                console.print(_render_help_panel())
                continue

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
            except Exception as exc:
                console.print(f"[red]错误：{exc}[/red]")
            continue

        # 处理自然语言指令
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
        except Exception as exc:
            console.print(f"[red]错误：{exc}[/red]")


if __name__ == "__main__":
    run_enhanced_interactive()