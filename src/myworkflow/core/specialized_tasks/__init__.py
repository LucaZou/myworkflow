"""Specialized tasks module."""

from .git_analysis import (
    git_log_analysis_task,
    multi_branch_git_log_task,
)

__all__ = [
    "git_log_analysis_task",
    "multi_branch_git_log_task",
]