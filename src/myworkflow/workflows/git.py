from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from enum import Enum

from pydantic import Field

from ..core.registry import global_task_registry
from ..core.task_spec import TaskContext, TaskExecutionResult, TaskParameters
from ..core.workflow import WorkflowStep


# ============ 定制任务层 ============

class GitLogFormat(str, Enum):
    """Git log 输出格式枚举"""
    ONELINE = "oneline"
    SHORT = "short"
    MEDIUM = "medium"
    FULL = "full"
    FULLER = "fuller"
    CUSTOM = "custom"


class GitLogAnalysisParameters(TaskParameters):
    """Git 日志分析任务参数"""
    
    repository_path: Optional[Path] = Field(default=None, description="Git 仓库路径")
    since: Optional[str] = Field(default=None, description="开始时间 (如: '2024-01-01', '1 week ago')")
    until: Optional[str] = Field(default=None, description="结束时间")
    author: Optional[str] = Field(default=None, description="作者过滤")
    branch: Optional[str] = Field(default=None, description="分支名称")
    format: GitLogFormat = Field(default=GitLogFormat.ONELINE, description="输出格式")
    custom_format: Optional[str] = Field(default=None, description="自定义格式字符串")
    max_count: Optional[int] = Field(default=None, description="最大提交数量")
    include_stats: bool = Field(default=False, description="包含统计信息")
    include_files: bool = Field(default=False, description="包含文件变更列表")


@global_task_registry.task(
    name="git_log_analysis",
    description="Analyze git commit history with advanced filtering and formatting",
    parameters_model=GitLogAnalysisParameters,
)
def git_log_analysis_task(context: TaskContext, params: GitLogAnalysisParameters) -> TaskExecutionResult:
    """高级 Git 日志分析任务，提供丰富的过滤和格式化选项"""
    
    # 构建 git log 命令参数
    git_args = ["log"]
    
    # 时间范围
    if params.since:
        git_args.extend(["--since", params.since])
    if params.until:
        git_args.extend(["--until", params.until])
    
    # 作者过滤
    if params.author:
        git_args.extend(["--author", params.author])
    
    # 分支
    if params.branch:
        git_args.append(params.branch)
    
    # 数量限制
    if params.max_count:
        git_args.extend(["-n", str(params.max_count)])
    
    # 格式设置
    if params.format == GitLogFormat.CUSTOM and params.custom_format:
        git_args.extend(["--pretty=format:" + params.custom_format])
    else:
        git_args.extend([f"--{params.format.value}"])
    
    # 统计信息
    if params.include_stats:
        git_args.append("--stat")
    
    # 文件变更
    if params.include_files:
        git_args.append("--name-only")
    
    # 调用基础 git_command 任务
    from ..core.registry import global_task_registry
    
    git_command_spec = global_task_registry.get("git_command")
    
    result = git_command_spec(
        context,
        args=git_args,
        cwd=params.repository_path,
        check=True
    )
    
    if not result.success:
        return result
    
    # 解析和增强输出
    log_output = result.data.get("stdout", "")
    commits = _parse_git_log(log_output, params.format)
    
    return TaskExecutionResult(
        success=True,
        data={
            "raw_output": log_output,
            "parsed_commits": commits,
            "commit_count": len(commits),
            "analysis_params": params.model_dump()
        }
    )


class MultiBranchGitLogParameters(TaskParameters):
    """多分支 Git 日志分析任务参数"""
    
    repository_path: Optional[Path] = Field(default=None, description="Git 仓库路径")
    author: Optional[str] = Field(default=None, description="作者过滤")
    output_directory: Path = Field(..., description="输出目录路径")
    remote_name: str = Field(default="origin", description="远程仓库名称")
    format: GitLogFormat = Field(default=GitLogFormat.MEDIUM, description="输出格式")
    include_stats: bool = Field(default=False, description="包含统计信息")
    since: Optional[str] = Field(default=None, description="开始时间")
    until: Optional[str] = Field(default=None, description="结束时间")


@global_task_registry.task(
    name="multi_branch_git_log",
    description="Analyze git logs across multiple remote branches and generate separate files",
    parameters_model=MultiBranchGitLogParameters,
)
def multi_branch_git_log_task(context: TaskContext, params: MultiBranchGitLogParameters) -> TaskExecutionResult:
    """多分支 Git 日志分析任务，为每个远程分支生成独立的日志文件"""
    
    from ..core.registry import global_task_registry
    
    # 获取任务规范
    git_command_spec = global_task_registry.get("git_command")
    write_file_spec = global_task_registry.get("write_file")
    ensure_directory_spec = global_task_registry.get("ensure_directory")
    
    # 1. 获取所有远程分支（直接获取所有分支，不使用 --no-merged）
    branches_result = git_command_spec(
        context,
        args=["branch", "-r"],
        cwd=params.repository_path,
        check=True
    )
    
    if not branches_result.success:
        return TaskExecutionResult(
            success=False,
            message="Failed to fetch remote branches"
        )
    
    # 解析远程分支列表
    branches_output = branches_result.data.get("stdout", "")
    remote_branches = _parse_remote_branches(branches_output, params.remote_name)
    
    if not remote_branches:
        return TaskExecutionResult(
            success=False,
            message=f"No remote branches found for remote '{params.remote_name}'"
        )
    
    context.logger.info(f"Found {len(remote_branches)} remote branches: {remote_branches}")
    
    # 2. 确保输出目录存在
    ensure_dir_result = ensure_directory_spec(context, path=params.output_directory)
    
    if not ensure_dir_result.success:
        return TaskExecutionResult(
            success=False,
            message=f"Failed to create output directory: {params.output_directory}"
        )
    
    # 3. 为每个分支生成日志
    branch_results = {}
    total_commits = 0
    
    for branch in remote_branches:
        context.logger.info(f"Processing branch: {branch}")
        
        # 构建 git log 命令参数
        git_args = ["log"]
        
        # 时间范围
        if params.since:
            git_args.extend(["--since", params.since])
        if params.until:
            git_args.extend(["--until", params.until])
        
        # 作者过滤
        if params.author:
            git_args.extend(["--author", params.author])
        
        # 分支
        git_args.append(f"{params.remote_name}/{branch}")
        
        # 格式设置
        git_args.extend([f"--{params.format.value}"])
        
        # 统计信息
        if params.include_stats:
            git_args.append("--stat")
        
        # 获取分支日志
        log_result = git_command_spec(
            context,
            args=git_args,
            cwd=params.repository_path,
            check=True
        )
        
        if not log_result.success:
            context.logger.warning(f"Failed to get log for branch {branch}: {log_result.message}")
            branch_results[branch] = {"success": False, "error": log_result.message}
            continue
        
        log_output = log_result.data.get("stdout", "")
        
        if not log_output.strip():
            context.logger.info(f"No commits found for branch {branch} with the specified filters")
            branch_results[branch] = {"success": True, "commits": 0, "message": "No commits found"}
            continue
        
        # 生成 Markdown 格式的内容
        md_content = _generate_markdown_content(branch, log_output, params)
        
        # 写入文件
        output_file = params.output_directory / f"{_sanitize_filename(branch)}.md"
        
        write_result = write_file_spec(
            context,
            path=output_file,
            content=md_content,
            ensure_parent=True
        )
        
        if write_result.success:
            commits_count = len([line for line in log_output.split('\n') if line.strip() and not line.startswith(' ')])
            total_commits += commits_count
            branch_results[branch] = {
                "success": True,
                "commits": commits_count,
                "file_path": str(output_file)
            }
            context.logger.info(f"Generated {output_file} with {commits_count} commits")
        else:
            branch_results[branch] = {"success": False, "error": write_result.message}
    
    # 4. 生成汇总信息
    successful_branches = [b for b, r in branch_results.items() if r.get("success")]
    failed_branches = [b for b, r in branch_results.items() if not r.get("success")]
    
    return TaskExecutionResult(
        success=len(successful_branches) > 0,
        data={
            "processed_branches": len(remote_branches),
            "successful_branches": len(successful_branches),
            "failed_branches": len(failed_branches),
            "total_commits": total_commits,
            "branch_results": branch_results,
            "output_directory": str(params.output_directory),
            "successful_branch_list": successful_branches,
            "failed_branch_list": failed_branches
        },
        message=f"Processed {len(successful_branches)}/{len(remote_branches)} branches successfully"
    )


# ============ 工作流层 ============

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


# ============ 辅助函数 ============

def _parse_git_log(log_output: str, format_type: GitLogFormat) -> List[Dict[str, str]]:
    """解析 git log 输出为结构化数据"""
    commits = []
    
    if format_type == GitLogFormat.ONELINE:
        for line in log_output.strip().split('\n'):
            if line.strip():
                parts = line.split(' ', 1)
                if len(parts) >= 2:
                    commits.append({
                        "hash": parts[0],
                        "message": parts[1]
                    })
    # 可以根据需要扩展其他格式的解析
    
    return commits


def _parse_remote_branches(branches_output: str, remote_name: str) -> List[str]:
    """解析远程分支列表"""
    branches = []
    
    for line in branches_output.strip().split('\n'):
        line = line.strip()
        if not line:
            continue
        
        # 移除 "origin/HEAD -> origin/main" 这样的行
        if "HEAD ->" in line:
            continue
        
        # 提取分支名
        if line.startswith(f"{remote_name}/"):
            branch_name = line[len(f"{remote_name}/"):]
            branches.append(branch_name)
    
    return branches


def _sanitize_filename(filename: str) -> str:
    """清理文件名，移除不安全字符"""
    # 替换不安全的字符
    safe_name = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # 移除多余的下划线
    safe_name = re.sub(r'_+', '_', safe_name)
    # 移除首尾下划线
    safe_name = safe_name.strip('_')
    
    return safe_name or "unnamed_branch"


def _generate_markdown_content(branch_name: str, log_output: str, params: MultiBranchGitLogParameters) -> str:
    """生成 Markdown 格式的分支日志内容"""
    
    # 统计提交数量
    commit_lines = [line for line in log_output.split('\n') if line.strip() and not line.startswith(' ')]
    commit_count = len(commit_lines)
    
    # 构建 Markdown 内容
    content = f"""# Git Log - {branch_name}

## 分支信息
- **分支名称**: {branch_name}
- **远程仓库**: {params.remote_name}
- **提交数量**: {commit_count}
- **生成时间**: {_get_current_timestamp()}

## 过滤条件
"""
    
    if params.author:
        content += f"- **作者**: {params.author}\n"
    if params.since:
        content += f"- **开始时间**: {params.since}\n"
    if params.until:
        content += f"- **结束时间**: {params.until}\n"
    
    content += f"- **格式**: {params.format.value}\n"
    content += f"- **包含统计**: {'是' if params.include_stats else '否'}\n"
    
    content += f"""
## 提交历史

```
{log_output}
```

---
*此文件由 MyWorkflow 自动生成*
"""
    
    return content


def _get_current_timestamp() -> str:
    """获取当前时间戳"""
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
