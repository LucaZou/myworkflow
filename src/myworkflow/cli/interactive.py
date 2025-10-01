from __future__ import annotations

import shlex
import sys
from typing import List, Optional

from click.exceptions import ClickException
from prompt_toolkit import prompt
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.key_binding import KeyBindings
from rich.align import Align
from rich.console import Console, Group
from rich.panel import Panel
from rich.text import Text
from typer.main import get_command

from .main import app, get_bootstrapper
from ..core.workflow.initialization import list_available_templates

console = Console()

key_bindings = KeyBindings()


@key_bindings.add("tab")
def _(event) -> None:
    buffer = event.current_buffer
    if buffer.complete_state:
        completion = buffer.complete_state.current_completion
        if completion is not None:
            buffer.apply_completion(completion)
    else:
        buffer.start_completion(select_first=True)


def _task_names() -> List[str]:
    try:
        return sorted(task.name for task in get_bootstrapper().registry.tasks())
    except Exception:
        return []


def _workflow_names() -> List[str]:
    try:
        return sorted(get_bootstrapper().workflow_registry.list_workflows())
    except Exception:
        return []


def _template_names() -> List[str]:
    try:
        return sorted(list_available_templates())
    except Exception:
        return []

# 命令分类和描述
COMMAND_CATEGORIES = {
    "Task Management": {
        "/task list": "列出所有可用的任务",
        "/task run": "运行指定的任务",
        "/interpret": "解析自然语言指令",
    },
    "Workflow Operations": {
        "/workflow run": "运行工作流序列",
        "/workflow list": "列出所有可用的工作流",
        "/workflow info": "显示工作流详细信息",
        "/workflow run-by-name": "根据名称运行工作流",
    },
    "Workflow Initialization": {
        "/workflow-init list-templates": "列出所有可用的工作流模板",
        "/workflow-init list-tasks": "列出所有可用的任务",
        "/workflow-init template-info": "显示模板详细信息",
        "/workflow-init init": "初始化或创建工作流",
        "/workflow-init status": "检查工作流目录状态",
    },
    "Configuration": {
        "/config init": "初始化配置文件",
        "/config status": "检查配置状态",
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
    "/workflow list",
    "/workflow-init list-templates",
    "/workflow-init list-tasks", 
    "/workflow-init status",
    "/events watch",
    "/help",
    "/exit"
}


class CommandCompleter(Completer):
    """命令自动补全器"""

    def __init__(self, commands: List[str]):
        self.commands = commands

    def get_completions(self, document, complete_event):
        before = document.text_before_cursor
        stripped = before.lstrip()

        # 获取所有可用的命令
        all_commands: List[str] = []
        for category, commands in COMMAND_CATEGORIES.items():
            all_commands.extend(commands.keys())

        # 如果不是斜杠命令，默认补全命令名称
        if not stripped.startswith("/"):
            current = document.get_word_before_cursor()
            for command in all_commands:
                if not current or command.startswith(current):
                    yield Completion(
                        command,
                        start_position=-len(current),
                        display=command,
                        display_meta=COMMAND_CATEGORIES[self._get_category(command)][command],
                    )
            return

        words = stripped.split()
        current_token = "" if before.endswith(" ") else document.get_word_before_cursor()

        if not words:
            return

        head = words[0]
        subcommand = words[1] if len(words) > 1 else ""

        if head == "/task" and subcommand == "run":
            # 如果已输入空格准备填任务名，展示全部任务
            if len(words) == 2 and not current_token:
                for task_name in _task_names():
                    yield Completion(task_name, start_position=0, display_meta="任务")
                return
            for task_name in _task_names():
                if not current_token or task_name.startswith(current_token):
                    yield Completion(task_name, start_position=-len(current_token), display_meta="任务")
            return

        if head == "/workflow" and subcommand:
            if subcommand == "run":
                if len(words) <= 3 and not current_token:
                    for task_name in _task_names():
                        yield Completion(task_name, start_position=0, display_meta="任务")
                    return
                for task_name in _task_names():
                    if not current_token or task_name.startswith(current_token):
                        yield Completion(task_name, start_position=-len(current_token), display_meta="任务")
                return
            if subcommand in {"info", "run-by-name"}:
                for workflow_name in _workflow_names():
                    if not current_token or workflow_name.startswith(current_token):
                        yield Completion(workflow_name, start_position=-len(current_token), display_meta="工作流")
                return

        if head == "/workflow-init" and subcommand:
            if subcommand == "template-info":
                for template_name in _template_names():
                    if not current_token or template_name.startswith(current_token):
                        yield Completion(template_name, start_position=-len(current_token), display_meta="模板")
                return
            if subcommand == "init":
                prev_tokens = stripped.split()
                # 当前 token 可能是 --template=<value>
                if current_token.startswith("--template="):
                    prefix = "--template="
                    stub = current_token[len(prefix) :]
                    for template_name in _template_names():
                        if not stub or template_name.startswith(stub):
                            yield Completion(
                                template_name,
                                start_position=-len(stub),
                                display_meta="模板",
                            )
                    return
                if current_token.startswith("--tasks="):
                    prefix = "--tasks="
                    stub = current_token[len(prefix) :]
                    last_value = stub.split(",")[-1]
                    for task_name in _task_names():
                        if not last_value or task_name.startswith(last_value):
                            yield Completion(
                                task_name,
                                start_position=-len(last_value),
                                display_meta="任务",
                            )
                    return

                if len(prev_tokens) >= 2:
                    previous = prev_tokens[-2]
                    if previous in {"--template", "-t"}:
                        for template_name in _template_names():
                            if not current_token or template_name.startswith(current_token):
                                yield Completion(
                                    template_name,
                                    start_position=-len(current_token),
                                    display_meta="模板",
                                )
                        return
                    if previous in {"--tasks"}:
                        for task_name in _task_names():
                            if not current_token or task_name.startswith(current_token):
                                yield Completion(
                                    task_name,
                                    start_position=-len(current_token),
                                    display_meta="任务",
                                )
                        return

        # 默认回退到命令补全
        for command in all_commands:
            if command.startswith(stripped):
                current_word = document.get_word_before_cursor()
                start = -len(current_word)
                if before.endswith("/" + current_word) or before.endswith("/"):
                    start -= 1
                yield Completion(
                    command,
                    start_position=start,
                    display=command,
                    display_meta=COMMAND_CATEGORIES[self._get_category(command)][command],
                )

    def _get_category(self, command: str) -> str:
        """获取命令所属的分类"""
        for category, commands in COMMAND_CATEGORIES.items():
            if command in commands:
                return category
        return "System"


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
                import termios
                import tty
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


def run_interactive() -> None:
    """启动MyWorkflow交互式shell（增强版）"""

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
                complete_while_typing=True,
                key_bindings=key_bindings,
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
                        complete_while_typing=True,
                        key_bindings=key_bindings,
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
