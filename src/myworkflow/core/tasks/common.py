from __future__ import annotations

import subprocess
from typing import List

from pydantic import Field

from ..registry import global_task_registry
from ..task_spec import TaskContext, TaskExecutionResult, TaskParameters


class EchoParameters(TaskParameters):
    """Parameters required by the echo task.

    Echo 任务所需的输入，主要是要回显的文本内容。
    """

    text: str = Field(..., description="Text to echo back to the user")


@global_task_registry.task(
    name="echo",
    description="Echo a message back to the console",
    parameters_model=EchoParameters,
)
def echo_task(context: TaskContext, params: EchoParameters) -> TaskExecutionResult:
    context.logger.info("echoing: %s", params.text)
    # 简单回显输入文本，用于测试整个任务执行链路。
    return TaskExecutionResult(success=True, data={"text": params.text})


class ShellParameters(TaskParameters):
    """Parameters required for running shell commands.

    Shell 任务需要的命令与可选的检查策略。
    """

    command: List[str] = Field(..., description="Command and arguments to execute")
    check: bool = Field(default=True, description="Raise if command returns non-zero exit code")


@global_task_registry.task(
    name="shell",
    description="Execute a shell command",
    parameters_model=ShellParameters,
)
def shell_task(context: TaskContext, params: ShellParameters) -> TaskExecutionResult:
    context.logger.info("running command: %s", " ".join(params.command))
    # 通过 subprocess 执行命令，并将标准输出/错误返回给调用方。
    completed = subprocess.run(params.command, capture_output=True, text=True, check=False)
    success = completed.returncode == 0
    if params.check and not success:
        context.logger.error("command failed with code %s", completed.returncode)
        return TaskExecutionResult(
            success=False,
            message=f"Command failed with exit code {completed.returncode}",
            data={
                "stdout": completed.stdout,
                "stderr": completed.stderr,
                "returncode": completed.returncode,
            },
        )
    return TaskExecutionResult(
        success=success,
        data={
            "stdout": completed.stdout,
            "stderr": completed.stderr,
            "returncode": completed.returncode,
        },
    )
