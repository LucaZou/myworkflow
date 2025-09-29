from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Dict, List, Optional

import typer
from pydantic import ValidationError
from watchdog.events import FileSystemEvent

from ..bootstrap import Bootstrapper, bootstrap
from ..core.task_spec import TaskExecutionResult
from ..core.workflow import WorkflowStep
from ..events.listener import EventListener, EventSpec
import shlex

from ..workflows import build_git_log_workflow


app = typer.Typer(help="Integrated workflow CLI")
app_task = typer.Typer(help="Work with individual tasks")
app.add_typer(app_task, name="task")
app_workflow = typer.Typer(help="Build and run workflows")
app.add_typer(app_workflow, name="workflow")
app_events = typer.Typer(help="Event driven automations")
app.add_typer(app_events, name="events")

_bootstrapper: Bootstrapper | None = None


def get_bootstrapper() -> Bootstrapper:
    """Return a memoized bootstrapper instance.

    返回懒加载的 Bootstrapper，避免重复初始化依赖。
    """

    global _bootstrapper
    if _bootstrapper is None:
        _bootstrapper = bootstrap()
    return _bootstrapper


def parse_key_value_pairs(pairs: List[str]) -> Dict[str, object]:
    """Convert CLI key=value inputs to a dictionary.

    将命令行传入的 key=value 组合解析为字典，支持 JSON 值。
    """

    result: Dict[str, object] = {}
    for pair in pairs:
        if "=" not in pair:
            raise typer.BadParameter(f"Invalid key=value pair: {pair}")
        key, value = pair.split("=", 1)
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
    name: str = typer.Argument(..., help="Name of the task to execute"),
    param: List[str] = typer.Option([], "--param", "-p", help="Task parameters as key=value (JSON supported)"),
) -> None:
    """Run a task by name with optional JSON parameters.

    根据任务名称执行任务，可选传入 JSON 解析的参数键值对。
    """

    bs = get_bootstrapper()
    context = bs.build_context()
    params = parse_key_value_pairs(param)
    try:
        result = bs.registry.get(name)(context, **params)
    except KeyError as exc:
        typer.secho(str(exc), fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc
    except ValidationError as exc:
        typer.secho(f"Parameter validation failed: {exc}", fg=typer.colors.RED)
        raise typer.Exit(code=2) from exc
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
        # 获取任务规范
        task_spec = bs.registry.get(prediction.task_name)
        
        # 验证参数并执行任务
        if hasattr(task_spec, 'ParametersModel') and task_spec.ParametersModel:
            # 使用参数模型验证参数
            validated_params = task_spec.ParametersModel(**prediction.parameters)
            result = task_spec.run(context, validated_params)
        else:
            # 直接调用任务函数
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
    tasks: List[str] = typer.Argument(..., help="Sequence of tasks to run"),
    parameters_file: Path = typer.Option(None, "--parameters", help="JSON file with per-task parameters"),
) -> None:
    """Run a sequential workflow defined via CLI arguments.

    将任务列表串联为工作流，通过 LangGraph 顺序执行。
    """

    if not tasks:
        typer.secho("No tasks provided", fg=typer.colors.RED)
        raise typer.Exit(code=4)
    bs = get_bootstrapper()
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
    result = bs.run_workflow(steps, entry=tasks[0], parameters=parameters)
    typer.echo(json.dumps(result, indent=2, default=str, ensure_ascii=False))


@app_workflow.command("git-log")
def workflow_git_log(
    output: Optional[Path] = typer.Option(None, help="Target file to write git log into"),
    arg: List[str] = typer.Option([], "--arg", "-a", help="Additional git log arguments"),
    cwd: Optional[Path] = typer.Option(None, help="Repository path (defaults to config or current dir)"),
    append: Optional[bool] = typer.Option(None, "--append/--no-append", help="Append to the target file instead of overwriting"),
) -> None:
    """Dump git log output into the specified file using reusable tasks."""

    bs = get_bootstrapper()

    config = bs.settings.app_config.get("workflows", {}).get("git_log", {})

    config_output = config.get("output_path")
    final_output: Optional[Path] = output or (Path(config_output).expanduser() if config_output else None)
    if final_output is None:
        typer.secho("未指定输出文件，请使用 --output 或在配置文件中设置 workflows.git_log.output_path。", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    final_args: Optional[List[str]] = None
    if arg:
        final_args = arg
    else:
        config_args = config.get("git_args")
        if isinstance(config_args, list):
            final_args = [str(item) for item in config_args]
        elif isinstance(config_args, str):
            try:
                final_args = shlex.split(config_args)
            except ValueError:
                final_args = config_args.split()

    if not final_args:
        final_args = ["log", "--oneline"]

    final_cwd: Optional[Path]
    if cwd:
        final_cwd = cwd
    else:
        config_cwd = config.get("cwd")
        if isinstance(config_cwd, str) and config_cwd:
            final_cwd = Path(config_cwd).expanduser()
        else:
            final_cwd = None

    if append is not None:
        final_append = append
    else:
        config_append = config.get("append", False)
        if isinstance(config_append, str):
            final_append = config_append.lower() in {"1", "true", "yes", "on"}
        else:
            final_append = bool(config_append)

    steps, parameters = build_git_log_workflow(
        output_path=final_output,
        git_args=final_args,
        cwd=final_cwd,
        append=final_append,
    )
    result = bs.run_workflow(steps, entry="git_command", parameters=parameters)
    typer.echo(json.dumps(result, indent=2, default=str, ensure_ascii=False))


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


if __name__ == "__main__":
    app()
