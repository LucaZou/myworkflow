from __future__ import annotations

import re
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import Field

from ..registry import global_task_registry
from ..task_spec import TaskContext, TaskExecutionResult, TaskParameters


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
    """执行 Git 日志分析任务"""
    import subprocess
    
    # 构建 git log 命令
    cmd = ["git", "log"]
    
    # 添加格式参数
    if params.format == GitLogFormat.CUSTOM and params.custom_format:
        cmd.extend(["--pretty=format:" + params.custom_format])
    else:
        cmd.extend([f"--{params.format.value}"])
    
    # 添加过滤参数
    if params.since:
        cmd.extend(["--since", params.since])
    if params.until:
        cmd.extend(["--until", params.until])
    if params.author:
        cmd.extend(["--author", params.author])
    if params.max_count:
        cmd.extend(["-n", str(params.max_count)])
    if params.branch:
        cmd.append(params.branch)
    
    # 添加统计信息
    if params.include_stats:
        cmd.append("--stat")
    
    # 添加文件变更列表
    if params.include_files:
        cmd.append("--name-only")
    
    try:
        # 执行命令
        result = subprocess.run(
            cmd,
            cwd=params.repository_path,
            capture_output=True,
            text=True,
            check=True
        )
        
        output = result.stdout
        
        # 解析输出
        parsed_commits = _parse_git_log(output, params.format)
        
        return TaskExecutionResult(
            success=True,
            data={
                "raw_output": output,
                "parsed_commits": parsed_commits,
                "commit_count": len(parsed_commits),
                "command": " ".join(cmd),
            }
        )
        
    except subprocess.CalledProcessError as e:
        return TaskExecutionResult(
            success=False,
            message=f"Git command failed: {e.stderr}",
            data={
                "command": " ".join(cmd),
                "stderr": e.stderr,
            }
        )


class MultiBranchGitLogParameters(TaskParameters):
    """多分支 Git 日志任务参数"""
    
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
    """执行多分支 Git 日志分析任务"""
    import subprocess
    
    try:
        # 确保输出目录存在
        params.output_directory.mkdir(parents=True, exist_ok=True)
        
        # 获取分支列表 - 先尝试远程分支，如果没有则使用本地分支
        branches_cmd = ["git", "branch", "-r"]
        branches_result = subprocess.run(
            branches_cmd,
            cwd=params.repository_path,
            capture_output=True,
            text=True,
            check=True
        )
        
        # 解析远程分支列表
        branches = _parse_remote_branches(branches_result.stdout, params.remote_name)
        
        # 如果没有远程分支，尝试获取本地分支
        if not branches:
            local_branches_cmd = ["git", "branch"]
            local_branches_result = subprocess.run(
                local_branches_cmd,
                cwd=params.repository_path,
                capture_output=True,
                text=True,
                check=True
            )
            branches = _parse_local_branches(local_branches_result.stdout)
        
        if not branches:
            return TaskExecutionResult(
                success=False,
                message=f"No branches found (remote: {params.remote_name}, local branches also checked)",
                data={
                    "remote_branches_output": branches_result.stdout,
                    "local_branches_output": local_branches_result.stdout if 'local_branches_result' in locals() else ""
                }
            )
        
        processed_branches = []
        failed_branches = []
        
        # 为每个分支生成日志
        for branch in branches:
            try:
                # 构建 git log 命令 - 对于本地分支，不使用remote_name前缀
                if branch in branches and f"{params.remote_name}/" not in branch:
                    # 这是本地分支
                    log_cmd = ["git", "log", branch]
                else:
                    # 这是远程分支
                    log_cmd = ["git", "log", f"{params.remote_name}/{branch}"]
                
                # 添加格式参数
                if params.format != GitLogFormat.CUSTOM:
                    log_cmd.extend([f"--pretty={params.format.value}"])
                else:
                    if hasattr(params, 'custom_format') and params.custom_format:
                        log_cmd.extend([f"--pretty=format:{params.custom_format}"])
                
                # 添加过滤参数
                if params.author:
                    log_cmd.extend(["--author", params.author])
                if params.since:
                    log_cmd.extend(["--since", params.since])
                if params.until:
                    log_cmd.extend(["--until", params.until])
                if params.include_stats:
                    log_cmd.append("--stat")
                
                # 执行命令
                log_result = subprocess.run(
                    log_cmd,
                    cwd=params.repository_path,
                    capture_output=True,
                    text=True,
                    check=True
                )
                
                # 生成文件名 - 直接使用分支名作为文件名
                safe_branch_name = _sanitize_filename(branch)
                output_file = params.output_directory / f"{safe_branch_name}.md"
                
                # 生成 Markdown 内容
                content = _generate_markdown_content(branch, log_result.stdout, params)
                
                # 写入文件
                output_file.write_text(content, encoding='utf-8')
                
                processed_branches.append({
                    "branch": branch,
                    "file": str(output_file),
                    "commit_count": len([line for line in log_result.stdout.split('\n') 
                                       if line.strip() and not line.startswith(' ')])
                })
                
            except subprocess.CalledProcessError as e:
                failed_branches.append({
                    "branch": branch,
                    "error": e.stderr or str(e)
                })
                continue
        
        # 生成汇总报告
        summary_file = params.output_directory / "summary.md"
        summary_content = _generate_summary_report(processed_branches, failed_branches, params)
        summary_file.write_text(summary_content, encoding='utf-8')
        
        return TaskExecutionResult(
            success=True,
            data={
                "processed_branches": processed_branches,
                "failed_branches": failed_branches,
                "total_branches": len(branches),
                "successful_count": len(processed_branches),
                "failed_count": len(failed_branches),
                "output_directory": str(params.output_directory),
                "summary_file": str(summary_file),
            }
        )
        
    except subprocess.CalledProcessError as e:
        return TaskExecutionResult(
            success=False,
            message=f"Failed to get remote branches: {e.stderr}",
            data={"command": " ".join(branches_cmd)}
        )
    except Exception as e:
        return TaskExecutionResult(
            success=False,
            message=f"Unexpected error: {str(e)}",
            data={}
        )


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


def _parse_local_branches(branches_output: str) -> List[str]:
    """解析本地分支列表"""
    branches = []
    
    for line in branches_output.strip().split('\n'):
        line = line.strip()
        if not line:
            continue
        
        # 移除当前分支的 * 标记
        if line.startswith('* '):
            line = line[2:]
        
        # 跳过 HEAD 分支
        if line == 'HEAD':
            continue
            
        branches.append(line)
    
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


def _generate_summary_report(processed_branches: List[Dict], failed_branches: List[Dict], params: MultiBranchGitLogParameters) -> str:
    """生成汇总报告"""
    content = f"""# 多分支 Git 日志导出汇总

## 导出信息
- **远程仓库**: {params.remote_name}
- **输出目录**: {params.output_directory}
- **生成时间**: {_get_current_timestamp()}
- **成功分支**: {len(processed_branches)}
- **失败分支**: {len(failed_branches)}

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
    
    if processed_branches:
        content += "\n## 成功处理的分支\n\n"
        for branch_info in processed_branches:
            content += f"- **{branch_info['branch']}**: {branch_info['commit_count']} 个提交 → [{branch_info['branch']}_log.md]({Path(branch_info['file']).name})\n"
    
    if failed_branches:
        content += "\n## 处理失败的分支\n\n"
        for branch_info in failed_branches:
            content += f"- **{branch_info['branch']}**: {branch_info['error']}\n"
    
    content += "\n---\n*此文件由 MyWorkflow 自动生成*\n"
    
    return content


def _get_current_timestamp() -> str:
    """获取当前时间戳"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")