from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import Field

from ..registry import global_task_registry
from ..task_spec import TaskContext, TaskExecutionResult, TaskParameters


class GitCommandParameters(TaskParameters):
    """Parameters used for executing git commands."""

    args: List[str] = Field(..., description="Arguments passed to git")
    cwd: Optional[Path] = Field(default=None, description="Repository directory")
    check: bool = Field(default=True, description="Raise on non-zero exit status")
    env: Optional[Dict[str, str]] = Field(default=None, description="Additional environment variables")


@global_task_registry.task(
    name="git_command",
    description="Execute a git command and capture its output",
    parameters_model=GitCommandParameters,
)
def git_command_task(context: TaskContext, params: GitCommandParameters) -> TaskExecutionResult:
    command = ["git", *params.args]
    context.logger.info("running git command: %s", " ".join(command))
    completed = subprocess.run(
        command,
        cwd=str(params.cwd) if params.cwd else None,
        env=params.env,
        capture_output=True,
        text=True,
        check=False,
    )
    success = completed.returncode == 0
    if params.check and not success:
        message = f"git command failed with exit code {completed.returncode}"
        context.logger.error(message)
        return TaskExecutionResult(
            success=False,
            message=message,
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
