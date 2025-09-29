from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ..workflow import WorkflowStep


def build_git_analysis_workflow(
    output_path: Path,
    *,
    since: Optional[str] = None,
    author: Optional[str] = None,
    include_stats: bool = False,
    repository_path: Optional[Path] = None,
) -> Tuple[Dict[str, WorkflowStep], Dict[str, Dict[str, object]]]:
    """构建 Git 分析工作流，使用定制的 git_log_analysis 任务"""
    
    steps = {
        "git_analysis": WorkflowStep(task_name="git_log_analysis", next_steps=["write_report"]),
        "write_report": WorkflowStep(task_name="write_file", next_steps=[]),
    }
    
    parameters = {
        "git_analysis": {
            "repository_path": str(repository_path) if repository_path else None,
            "since": since,
            "author": author,
            "include_stats": include_stats,
            "format": "medium",
        },
        "write_report": {
            "path": str(output_path),
            "content_from_task": "git_analysis",
            "content_key": "raw_output",
            "ensure_parent": True,
        }
    }
    
    return steps, parameters


def build_multi_branch_git_log_workflow(
    output_directory: Path,
    *,
    author: Optional[str] = None,
    repository_path: Optional[Path] = None,
    remote_name: str = "origin",
    since: Optional[str] = None,
    until: Optional[str] = None,
    include_stats: bool = False,
) -> Tuple[Dict[str, WorkflowStep], Dict[str, Dict[str, object]]]:
    """构建多分支 Git 日志导出工作流"""
    
    steps = {
        "multi_branch_analysis": WorkflowStep(task_name="multi_branch_git_log", next_steps=["notify"]),
        "notify": WorkflowStep(task_name="desktop_notification", next_steps=[]),
    }
    
    parameters = {
        "multi_branch_analysis": {
            "repository_path": str(repository_path) if repository_path else None,
            "author": author,
            "output_directory": str(output_directory),
            "remote_name": remote_name,
            "format": "medium",
            "include_stats": include_stats,
            "since": since,
            "until": until,
        },
        "notify": {
            "title": "多分支 Git 日志导出完成",
            "message": f"已成功导出到 {output_directory}",
            "timeout": 5000,
        }
    }
    
    return steps, parameters