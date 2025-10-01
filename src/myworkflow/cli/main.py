from __future__ import annotations

import json
import logging
import time
from contextlib import contextmanager
from difflib import get_close_matches
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Sequence

import typer
from pydantic import ValidationError
from watchdog.events import FileSystemEvent

from ..bootstrap import Bootstrapper, bootstrap
from ..core.config.initialization import get_config_status, init_config
from ..core.task_spec import TaskExecutionResult
from ..core.workflow.definition import WorkflowStep
from ..core.workflow.initialization import (
    get_workflow_status, init_workflow, list_available_tasks, 
    list_available_templates, get_template_info
)
from ..events.listener import EventListener, EventSpec
from rich.console import Console

app = typer.Typer(help="Integrated workflow CLI")
app_task = typer.Typer(help="Work with individual tasks")
app.add_typer(app_task, name="task")
app_workflow = typer.Typer(help="Build and run workflows")
app.add_typer(app_workflow, name="workflow")
app_events = typer.Typer(help="Event driven automations")
app.add_typer(app_events, name="events")
app_config = typer.Typer(help="Configuration management")
app.add_typer(app_config, name="config")
app_workflow_init = typer.Typer(help="Workflow template initialization")
app.add_typer(app_workflow_init, name="workflow-init")

_bootstrapper: Bootstrapper | None = None
console = Console()


def get_bootstrapper() -> Bootstrapper:
    """Return a memoized bootstrapper instance.

    返回懒加载的 Bootstrapper，避免重复初始化依赖。
    """

    global _bootstrapper
    if _bootstrapper is None:
        _bootstrapper = bootstrap()
    return _bootstrapper


def _task_names() -> List[str]:
    return sorted(task.name for task in get_bootstrapper().registry.tasks())


def _workflow_names() -> List[str]:
    return sorted(get_bootstrapper().workflow_registry.list_workflows())


def _template_names() -> List[str]:
    return sorted(list_available_templates())


def task_name_autocomplete(_: typer.Context, __: List[str], incomplete: str) -> List[str]:
    return [name for name in _task_names() if name.startswith(incomplete)]


def workflow_name_autocomplete(_: typer.Context, __: List[str], incomplete: str) -> List[str]:
    return [name for name in _workflow_names() if name.startswith(incomplete)]


def template_name_autocomplete(_: typer.Context, __: List[str], incomplete: str) -> List[str]:
    return [name for name in _template_names() if name.startswith(incomplete)]


def _show_not_found(kind: str, value: str, choices: Sequence[str], hint: Optional[str] = None) -> None:
    typer.secho(f"❌ 未找到{kind}: {value}", fg=typer.colors.RED)
    matches = get_close_matches(value, choices, n=3, cutoff=0.45)
    if matches:
        typer.echo(f"💡 相近的{kind}: {', '.join(matches)}")
    if hint:
        typer.echo(hint)


@contextmanager
def track_status(message: str) -> Iterator[None]:
    start = time.perf_counter()
    try:
        with console.status(f"[bold cyan]{message}[/bold cyan]", spinner="dots"):
            yield
    except Exception:
        elapsed = time.perf_counter() - start
        console.print(f"[red]✖[/red] {message} 失败（{elapsed:.2f}s）")
        raise
    else:
        elapsed = time.perf_counter() - start
        console.print(f"[green]✔[/green] {message} 完成，用时 {elapsed:.2f}s")


def parse_key_value_pairs(pairs: List[str]) -> Dict[str, object]:
    """Convert CLI key=value inputs to a dictionary.

    将命令行传入的 key=value 组合解析为字典，支持 JSON 值。
    """

    result: Dict[str, object] = {}
    for pair in pairs:
        if "=" not in pair:
            raise typer.BadParameter(
                f"参数 '{pair}' 缺少 '=' 分隔符，格式应为 key=value，可使用 JSON 作为值"
            )
        key, value = pair.split("=", 1)
        if not key:
            raise typer.BadParameter("参数名不能为空，请使用 name=value 的形式")
        try:
            result[key] = json.loads(value)
        except json.JSONDecodeError:
            result[key] = value
    return result


def render_result(result: TaskExecutionResult) -> None:
    """Pretty-print task execution results.

    在终端中以彩色输出任务执行结果，便于快速确认状态。
    """

    status_color = typer.colors.GREEN if result.success else typer.colors.RED
    typer.secho(f"success: {result.success}", fg=status_color)
    if result.message:
        typer.echo(f"message: {result.message}")
    if result.data:
        typer.echo(json.dumps(result.data, indent=2, ensure_ascii=False))


@app.callback()
def main(log_level: str = typer.Option("INFO", help="Logging level (DEBUG, INFO, WARNING, ERROR)")) -> None:
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.getLogger("myworkflow").setLevel(level)


@app_task.command("list")
def list_tasks() -> None:
    """Display registered tasks in Chinese-friendly output."""

    bs = get_bootstrapper()
    typer.echo("Registered tasks:")
    for task in bs.registry.tasks():
        typer.echo(f"- {task.name}: {getattr(task, 'description', '')}")


@app_task.command("run")
def run_task(
    name: str = typer.Argument(
        ...,
        help="Name of the task to execute",
        autocompletion=task_name_autocomplete,
    ),
    param: List[str] = typer.Option(
        [],
        "--param",
        "-p",
        help="Task parameters as key=value (JSON supported)",
    ),
) -> None:
    """Run a task by name with optional JSON parameters.

    根据任务名称执行任务，可选传入 JSON 解析的参数键值对。
    """

    bs = get_bootstrapper()
    available = _task_names()
    if name not in available:
        _show_not_found("任务", name, available, "使用 `myworkflow task list` 查看可用任务")
        raise typer.Exit(code=1)

    try:
        params = parse_key_value_pairs(param)
    except typer.BadParameter as exc:
        typer.secho(f"参数解析失败: {exc}", fg=typer.colors.RED)
        raise typer.Exit(code=2) from exc

    context = bs.build_context()
    result: TaskExecutionResult
    try:
        with track_status(f"执行任务 '{name}'"):
            task_spec = bs.registry.get(name)
            result = task_spec(context, **params)
    except ValidationError as exc:
        typer.secho("参数验证失败:", fg=typer.colors.RED)
        for error in exc.errors():
            field = error.get("loc", ["unknown"])[0]
            typer.echo(f"  • {field}: {error.get('msg', 'validation error')}")
        raise typer.Exit(code=2) from exc
    except Exception as exc:  # noqa: BLE001
        typer.secho(f"任务执行失败: {exc}", fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc

    render_result(result)


@app.command("interpret")
def interpret(
    instruction: str = typer.Argument(..., help="Natural language instruction"),
    execute: bool = typer.Option(False, help="Execute the inferred task"),
    auto_confirm: bool = typer.Option(False, help="Skip confirmation before execution"),
) -> None:
    """Interpret natural language instruction and optionally execute.

    调用 LLM 解析自然语言指令，可选直接执行预测出的任务。
    """

    bs = get_bootstrapper()
    prediction = bs.interpret_intent(instruction)
    
    if not prediction.task_name:
        typer.secho("No matching task found", fg=typer.colors.YELLOW)
        typer.echo(f"LLM raw response: {prediction.raw_text}")
        
        # 提供建议
        typer.echo("\n💡 建议:")
        typer.echo("• 尝试使用更具体的描述")
        typer.echo("• 查看可用任务: myworkflow task list")
        typer.echo("• 使用直接命令: myworkflow task run <task_name>")
        raise typer.Exit(code=3)
    
    typer.echo(f"✅ 预测任务: {prediction.task_name} (置信度={prediction.confidence:.2f})")
    if prediction.parameters:
        typer.echo(f"📋 参数: {prediction.parameters}")
    
    if not execute:
        return
    
    if not auto_confirm:
        proceed = typer.confirm("🚀 执行此任务?", default=False)
        if not proceed:
            typer.echo("❌ 已取消")
            return
    
    context = bs.build_context()
    try:
        task_spec = bs.registry.get(prediction.task_name)

        with track_status(f"执行预测任务 '{prediction.task_name}'"):
            if hasattr(task_spec, "ParametersModel") and task_spec.ParametersModel:
                validated_params = task_spec.ParametersModel(**prediction.parameters)
                result = task_spec.run(context, validated_params)
            else:
                result = task_spec(context, **prediction.parameters)

    except ValidationError as exc:
        typer.secho(f"❌ 参数验证失败:", fg=typer.colors.RED)
        for error in exc.errors():
            field = error.get('loc', ['unknown'])[0]
            msg = error.get('msg', 'validation error')
            typer.echo(f"  • {field}: {msg}")
        
        # 提供参数建议
        typer.echo(f"\n💡 任务 '{prediction.task_name}' 需要的参数:")
        try:
            task_spec = bs.registry.get(prediction.task_name)
            if hasattr(task_spec, 'ParametersModel') and task_spec.ParametersModel:
                fields = task_spec.ParametersModel.model_fields
                for field_name, field_info in fields.items():
                    required = "必需" if field_info.is_required() else "可选"
                    desc = field_info.description or "无描述"
                    typer.echo(f"  • {field_name} ({required}): {desc}")
        except Exception:
            pass
            
        raise typer.Exit(code=2) from exc
    except Exception as exc:
        typer.secho(f"❌ 任务执行失败: {str(exc)}", fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc
    
    render_result(result)


@app_workflow.command("run")
def run_workflow(
    tasks: List[str] = typer.Argument(
        ...,
        help="Sequence of tasks to run",
        autocompletion=task_name_autocomplete,
    ),
    parameters_file: Path = typer.Option(None, "--parameters", help="JSON file with per-task parameters"),
) -> None:
    """Run a sequential workflow defined via CLI arguments.

    将任务列表串联为工作流，通过 LangGraph 顺序执行。
    """

    if not tasks:
        typer.secho("No tasks provided", fg=typer.colors.RED)
        raise typer.Exit(code=4)
    bs = get_bootstrapper()
    available = _task_names()
    for task_name in tasks:
        if task_name not in available:
            _show_not_found("任务", task_name, available, "使用 `myworkflow task list` 查看可用任务")
            raise typer.Exit(code=1)

    steps: Dict[str, WorkflowStep] = {}
    for idx, task_name in enumerate(tasks):
        next_steps = [tasks[idx + 1]] if idx + 1 < len(tasks) else []
        steps[task_name] = WorkflowStep(task_name=task_name, next_steps=next_steps)
    parameters: Dict[str, Dict[str, object]] | None = None
    if parameters_file:
        try:
            parameters = json.loads(parameters_file.read_text())
        except json.JSONDecodeError as exc:
            typer.secho(f"Failed to parse parameters file: {exc}", fg=typer.colors.RED)
            raise typer.Exit(code=5) from exc
    with track_status("执行临时工作流"):
        result = bs.run_workflow(steps, entry=tasks[0], parameters=parameters)
    typer.echo(json.dumps(result, indent=2, default=str, ensure_ascii=False))


@app_workflow.command("list")
def list_workflows() -> None:
    """List all available workflows.

    列出所有可用的工作流。
    """
    bs = get_bootstrapper()
    workflows = bs.workflow_registry.list_workflows()
    
    if not workflows:
        typer.secho("No workflows found", fg=typer.colors.YELLOW)
        return
    
    typer.secho("Available workflows:", fg=typer.colors.GREEN, bold=True)
    for name in sorted(workflows):
        config = bs.workflow_registry.get(name)
        typer.echo(f"  {name}: {config.description}")


@app_workflow.command("info")
def workflow_info(
    name: str = typer.Argument(
        ...,
        help="Workflow name",
        autocompletion=workflow_name_autocomplete,
    )
) -> None:
    """Show detailed information about a workflow.

    显示工作流的详细信息。
    """
    bs = get_bootstrapper()
    try:
        config = bs.workflow_registry.get(name)
        
        typer.secho(f"Workflow: {config.name}", fg=typer.colors.GREEN, bold=True)
        typer.echo(f"Description: {config.description}")
        typer.echo(f"Version: {config.version}")
        if config.author:
            typer.echo(f"Author: {config.author}")
        if config.tags:
            typer.echo(f"Tags: {', '.join(config.tags)}")
        
        typer.secho("\nSteps:", fg=typer.colors.BLUE, bold=True)
        for step_name, step_config in config.steps.items():
            typer.echo(f"  {step_name}:")
            typer.echo(f"    Task: {step_config.task_name}")
            typer.echo(f"    Description: {step_config.description}")
            if step_config.next_steps:
                typer.echo(f"    Next: {', '.join(step_config.next_steps)}")
        
    except KeyError:
        _show_not_found("工作流", name, _workflow_names(), "使用 `myworkflow workflow list` 查看全部工作流")
        raise typer.Exit(code=1)


@app_workflow.command("run-by-name")
def run_workflow_by_name(
    name: str = typer.Argument(
        ...,
        help="Workflow name to run",
        autocompletion=workflow_name_autocomplete,
    )
) -> None:
    """Run a workflow by its registered name.

    根据注册的工作流名称运行工作流。
    """
    bs = get_bootstrapper()
    try:
        with track_status(f"执行工作流 '{name}'"):
            result = bs.run_workflow_by_name(name)
        typer.echo(json.dumps(result, indent=2, default=str, ensure_ascii=False))
    except KeyError:
        _show_not_found("工作流", name, _workflow_names(), "使用 `myworkflow workflow list` 查看全部工作流")
        raise typer.Exit(code=1)
    except Exception as exc:
        typer.secho(f"Workflow execution failed: {exc}", fg=typer.colors.RED)
        raise typer.Exit(code=2) from exc


@app_events.command("watch")
def watch_events(
    path: Path = typer.Option(Path.cwd(), help="Path to watch for events"),
    recursive: bool = typer.Option(True, help="Watch directories recursively"),
) -> None:
    """Watch filesystem events and stream changes to console.

    启动文件系统监听，将发生的事件实时输出到终端。
    """

    bs = get_bootstrapper()
    listener = EventListener(logger=logging.getLogger("myworkflow.events"))

    def callback(event: FileSystemEvent) -> None:
        typer.echo(f"Event: {event.event_type} -> {event.src_path}")

    try:
        listener.start([EventSpec(path=path, recursive=recursive)], callback)
        typer.echo("Watching for events. Press Ctrl+C to stop.")
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        typer.echo("Stopping listener...")
    finally:
        listener.stop()


# Configuration management commands
@app_config.command("init")
def config_init(
    force: bool = typer.Option(False, "--force", "-f", help="覆盖已存在的配置文件"),
    base_path: Optional[Path] = typer.Option(None, "--path", "-p", help="配置文件基础路径")
) -> None:
    """初始化配置文件。
    
    仅创建 app_config.json 配置文件。
    """
    if base_path is None:
        base_path = Path.cwd()
    
    typer.echo(f"正在初始化配置文件到: {base_path}")
    
    try:
        config_results = init_config(base_path, force=force)
        
        # 检查是否有文件被创建
        created_files = {name: info for name, info in config_results.items() if info["created"]}
        existing_files = {name: info for name, info in config_results.items() if not info["created"]}
        
        if created_files:
            typer.echo("✅ 已创建以下配置文件:")
            for config_name, info in created_files.items():
                typer.echo(f"  - {config_name}: {info['path']}")
        
        if existing_files:
            if created_files:
                typer.echo("ℹ️  以下配置文件已存在:")
            else:
                typer.echo("ℹ️  所有配置文件已存在，使用 --force 强制覆盖")
            for config_name, info in existing_files.items():
                typer.echo(f"  - {config_name}: {info['path']}")
            
    except Exception as e:
        typer.echo(f"❌ 配置初始化失败: {e}", err=True)
        raise typer.Exit(1)


@app_config.command("status")
def config_status(
    base_path: Optional[Path] = typer.Option(None, "--path", "-p", help="配置文件基础路径")
) -> None:
    """检查配置文件状态。"""
    if base_path is None:
        base_path = Path.cwd()
    
    status = get_config_status(base_path)
    
    typer.echo(f"配置文件状态 (基础路径: {base_path}):")
    for config_type, exists in status.items():
        status_icon = "✅" if exists else "❌"
        typer.echo(f"  {status_icon} {config_type}: {'存在' if exists else '不存在'}")


@app_config.command("auto-init")
def config_auto_init(
    base_path: Optional[Path] = typer.Option(None, "--path", "-p", help="配置文件基础路径")
) -> None:
    """自动初始化缺失的配置文件。
    
    仅创建不存在的配置文件，不会覆盖已有文件。
    """
    if base_path is None:
        base_path = Path.cwd()
    
    try:
        # 使用init_config函数替代auto_init_missing_configs
        created_files = init_config(base_path, force=False)
        
        if created_files:
            typer.echo("✅ 已自动创建缺失的配置文件:")
            for config_type, info in created_files.items():
                if info.get("created", False):
                    typer.echo(f"  - {config_type}: {info['path']}")
        else:
            typer.echo("ℹ️  所有必要的配置文件都已存在")
            
    except Exception as e:
        typer.echo(f"❌ 自动配置初始化失败: {e}", err=True)
        raise typer.Exit(1)


# ===== 工作流初始化命令 =====

@app_workflow_init.command("list-templates")
def list_workflow_templates() -> None:
    """列出所有可用的工作流模板。"""
    templates = list_available_templates()
    
    if not templates:
        typer.echo("❌ 没有可用的工作流模板")
        return
    
    typer.echo("📋 可用的工作流模板:")
    for template in templates:
        template_info = get_template_info(template)
        if template_info:
            description = template_info.get('description', '无描述')
            tags = ', '.join(template_info.get('tags', []))
            typer.echo(f"  • {template}: {description}")
            if tags:
                typer.echo(f"    标签: {tags}")
        else:
            typer.echo(f"  • {template}")


@app_workflow_init.command("list-tasks")
def list_workflow_tasks() -> None:
    """列出所有可用的任务。"""
    tasks = list_available_tasks()
    
    if not tasks:
        typer.echo("❌ 没有可用的任务")
        return
    
    typer.echo("📋 可用的任务:")
    for task in tasks:
        typer.echo(f"  • {task}")


@app_workflow_init.command("template-info")
def show_template_info(
    template_name: str = typer.Argument(
        ...,
        help="模板名称",
        autocompletion=template_name_autocomplete,
    )
) -> None:
    """显示指定模板的详细信息。"""
    template_info = get_template_info(template_name)
    
    if not template_info:
        _show_not_found("模板", template_name, _template_names(), "使用 `myworkflow workflow-init list-templates` 查看可用模板")
        raise typer.Exit(1)
    
    typer.echo(f"📋 模板信息: {template_name}")
    typer.echo(f"  名称: {template_info.get('name', 'N/A')}")
    typer.echo(f"  版本: {template_info.get('version', 'N/A')}")
    typer.echo(f"  描述: {template_info.get('description', 'N/A')}")
    typer.echo(f"  作者: {template_info.get('author', 'N/A')}")
    
    tags = template_info.get('tags', [])
    if tags:
        typer.echo(f"  标签: {', '.join(tags)}")
    
    steps = template_info.get('steps', {})
    if steps:
        typer.echo(f"  步骤数量: {len(steps)}")
        typer.echo("  步骤列表:")
        for step_name, step_config in steps.items():
            task = step_config.get('task', 'N/A')
            desc = step_config.get('description', 'N/A')
            typer.echo(f"    • {step_name}: {task} - {desc}")


@app_workflow_init.command("init")
def init_workflow_template(
    template: Optional[str] = typer.Option(
        None,
        "--template",
        "-t",
        help="预定义模板名称",
        autocompletion=template_name_autocomplete,
    ),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="工作流名称"),
    tasks: Optional[str] = typer.Option(None, "--tasks", help="自定义任务列表（逗号分隔）"),
    description: str = typer.Option("", "--description", "-d", help="工作流描述"),
    output_dir: Optional[Path] = typer.Option(None, "--output", "-o", help="输出目录，默认为配置目录中的 workflows 子目录"),
    force: bool = typer.Option(False, "--force", "-f", help="强制覆盖已存在的文件"),
) -> None:
    """初始化工作流模板文件。
    
    支持两种模式：
    1. 使用预定义模板: --template <template_name> [--name <output_name>]
    2. 创建自定义工作流: --name <workflow_name> --tasks <task1,task2,task3>
    """
    
    # 验证输入参数
    if template and tasks:
        typer.echo("❌ 不能同时指定模板和自定义任务列表", err=True)
        raise typer.Exit(1)
    
    if not template and not (name and tasks):
        typer.echo("❌ 必须指定模板名称或者工作流名称和任务列表", err=True)
        typer.echo("💡 使用示例:")
        typer.echo("  • 使用模板: myworkflow workflow-init init --template simple_sequence")
        typer.echo("  • 自定义工作流: myworkflow workflow-init init --name my_workflow --tasks echo,shell")
        raise typer.Exit(1)
    
    try:
        if template and template not in _template_names():
            _show_not_found("模板", template, _template_names(), "使用 `myworkflow workflow-init list-templates` 查看可用模板")
            raise typer.Exit(1)

        if template:
            # 使用预定义模板
            with track_status(f"应用模板 '{template}'"):
                result = init_workflow(
                    workflow_dir=output_dir,
                    template=template,
                    name=name,
                    force=force
                )
        else:
            # 创建自定义工作流
            task_list = [task.strip() for task in tasks.split(',')]
            available_tasks = _task_names()
            for task_name in task_list:
                if task_name and task_name not in available_tasks:
                    _show_not_found("任务", task_name, available_tasks, "使用 `myworkflow task list` 查看可用任务")
                    raise typer.Exit(1)
            with track_status(f"创建工作流 '{name}'"):
                result = init_workflow(
                    workflow_dir=output_dir,
                    name=name,
                    tasks=task_list,
                    description=description,
                    force=force
                )

        # 显示结果
        for workflow_name, info in result.items():
            if info['created']:
                typer.echo(f"✅ 已创建工作流: {workflow_name}")
                typer.echo(f"   文件路径: {info['path']}")
                typer.echo(f"   类型: {'模板' if info['type'] == 'template' else '自定义'}")
            else:
                typer.echo(f"ℹ️  工作流已存在: {workflow_name}")
                typer.echo(f"   文件路径: {info['path']}")
                typer.echo("   使用 --force 强制覆盖")
                
    except ValueError as e:
        typer.echo(f"❌ 参数错误: {e}", err=True)
        raise typer.Exit(1)
    except Exception as e:
        typer.echo(f"❌ 工作流初始化失败: {e}", err=True)
        raise typer.Exit(1)


@app_workflow_init.command("status")
def workflow_init_status(
    base_path: Optional[Path] = typer.Option(None, "--path", "-p", help="基础路径")
) -> None:
    """检查工作流目录和文件状态。"""
    if base_path is None:
        base_path = Path.cwd()
    
    status = get_workflow_status(base_path)
    
    typer.echo(f"工作流状态 (基础路径: {base_path}):")
    
    # 检查工作流目录
    if status['workflow_dir']:
        typer.echo("  ✅ .myworkflow/workflows/ 目录: 存在")
    else:
        typer.echo("  ❌ .myworkflow/workflows/ 目录: 不存在")
    
    # 检查工作流文件
    workflows = status.get('workflows', {})
    if workflows:
        typer.echo(f"  📋 工作流文件 ({len(workflows)} 个):")
        for workflow_name in workflows:
            typer.echo(f"    • {workflow_name}.json")
    else:
        typer.echo("  📋 工作流文件: 无")


if __name__ == "__main__":
    app()
