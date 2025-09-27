from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional

from pydantic import Field

from ..registry import global_task_registry
from ..task_spec import TaskContext, TaskExecutionResult, TaskParameters


class WriteFileParameters(TaskParameters):
    """Parameters for writing text content into a file.

    支持直接写入文本或引用前序任务产出的数据。
    """

    path: Path = Field(..., description="目标文件路径")
    content: Optional[str] = Field(None, description="直接写入的文本内容")
    content_from_task: Optional[str] = Field(
        default=None,
        description="引用缓存中某个任务的执行结果作为内容",
    )
    content_key: str = Field(
        default="stdout",
        description="从前序任务结果中提取内容时使用的数据键",
    )
    encoding: str = Field(default="utf-8", description="写入所使用的文本编码")
    append: bool = Field(default=False, description="是否以追加模式写入")
    ensure_parent: bool = Field(default=True, description="必要时是否创建父目录")


@global_task_registry.task(
    name="write_file",
    description="Write text content into a file",
    parameters_model=WriteFileParameters,
)
def write_file_task(context: TaskContext, params: WriteFileParameters) -> TaskExecutionResult:
    if params.content is None and not params.content_from_task:
        return TaskExecutionResult(success=False, message="No content provided for write_file")

    if params.content_from_task:
        source_result = context.cache.get(params.content_from_task)
        if not source_result:
            return TaskExecutionResult(
                success=False,
                message=f"No cached result found for task '{params.content_from_task}'",
            )
        content_value = source_result.data.get(params.content_key)
        if content_value is None:
            return TaskExecutionResult(
                success=False,
                message=f"Cached result for task '{params.content_from_task}' lacks key '{params.content_key}'",
            )
        content = str(content_value)
    else:
        content = params.content or ""

    path = params.path
    if params.ensure_parent:
        path.parent.mkdir(parents=True, exist_ok=True)

    mode = "a" if params.append else "w"
    with path.open(mode, encoding=params.encoding) as handle:
        handle.write(content)

    context.logger.info("Wrote content to %s", path)
    return TaskExecutionResult(success=True, data={"path": str(path), "mode": mode})


class ReadFileParameters(TaskParameters):
    path: Path = Field(..., description="要读取的文件路径")
    encoding: str = Field(default="utf-8", description="读取文件所使用的编码")


@global_task_registry.task(
    name="read_file",
    description="Read text content from a file",
    parameters_model=ReadFileParameters,
)
def read_file_task(context: TaskContext, params: ReadFileParameters) -> TaskExecutionResult:
    path = params.path
    if not path.exists():
        return TaskExecutionResult(success=False, message=f"File not found: {path}")
    content = path.read_text(encoding=params.encoding)
    context.logger.info("Read file %s", path)
    return TaskExecutionResult(success=True, data={"path": str(path), "content": content})


class CopyFileParameters(TaskParameters):
    source: Path = Field(..., description="源文件路径")
    destination: Path = Field(..., description="目标文件路径")
    overwrite: bool = Field(default=True, description="目标存在时是否覆盖")


@global_task_registry.task(
    name="copy_file",
    description="Copy a file to another location",
    parameters_model=CopyFileParameters,
)
def copy_file_task(context: TaskContext, params: CopyFileParameters) -> TaskExecutionResult:
    if not params.source.exists():
        return TaskExecutionResult(success=False, message=f"Source file not found: {params.source}")
    if params.destination.exists() and not params.overwrite:
        return TaskExecutionResult(success=False, message=f"Destination exists: {params.destination}")
    params.destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(params.source, params.destination)
    context.logger.info("Copied %s -> %s", params.source, params.destination)
    return TaskExecutionResult(success=True, data={"destination": str(params.destination)})


class MoveFileParameters(TaskParameters):
    source: Path = Field(..., description="源路径（文件或目录）")
    destination: Path = Field(..., description="目标路径")
    overwrite: bool = Field(default=True, description="目标存在时是否覆盖")


@global_task_registry.task(
    name="move_path",
    description="Move or rename a file or directory",
    parameters_model=MoveFileParameters,
)
def move_path_task(context: TaskContext, params: MoveFileParameters) -> TaskExecutionResult:
    if not params.source.exists():
        return TaskExecutionResult(success=False, message=f"Source path not found: {params.source}")
    if params.destination.exists():
        if not params.overwrite:
            return TaskExecutionResult(success=False, message=f"Destination exists: {params.destination}")
        if params.destination.is_dir():
            shutil.rmtree(params.destination)
        else:
            params.destination.unlink()
    params.destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(params.source), str(params.destination))
    context.logger.info("Moved %s -> %s", params.source, params.destination)
    return TaskExecutionResult(success=True, data={"destination": str(params.destination)})


class EnsureDirectoryParameters(TaskParameters):
    path: Path = Field(..., description="需要确保存在的目录")
    parents: bool = Field(default=True, description="是否递归创建父级目录")


@global_task_registry.task(
    name="ensure_directory",
    description="Ensure a directory exists",
    parameters_model=EnsureDirectoryParameters,
)
def ensure_directory_task(context: TaskContext, params: EnsureDirectoryParameters) -> TaskExecutionResult:
    params.path.mkdir(parents=params.parents, exist_ok=True)
    context.logger.info("Ensured directory %s", params.path)
    return TaskExecutionResult(success=True, data={"path": str(params.path)})
