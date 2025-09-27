from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ..core.workflow import WorkflowStep


def build_git_log_workflow(
    output_path: Path,
    *,
    git_args: Optional[List[str]] = None,
    cwd: Optional[Path] = None,
    append: bool = False,
) -> Tuple[Dict[str, WorkflowStep], Dict[str, Dict[str, object]]]:
    """Create workflow definition & parameters to dump git log into a file."""

    steps = {
        "git_command": WorkflowStep(task_name="git_command", next_steps=["write_file"]),
        "write_file": WorkflowStep(task_name="write_file", next_steps=[]),
    }

    git_parameters: Dict[str, object] = {
        "args": git_args or ["log", "--oneline"],
        "check": True,
    }
    if cwd is not None:
        git_parameters["cwd"] = str(cwd)

    write_parameters: Dict[str, object] = {
        "path": str(output_path),
        "content_from_task": "git_command",
        "content_key": "stdout",
        "append": append,
        "ensure_parent": True,
    }

    parameters: Dict[str, Dict[str, object]] = {
        "git_command": git_parameters,
        "write_file": write_parameters,
    }
    return steps, parameters
