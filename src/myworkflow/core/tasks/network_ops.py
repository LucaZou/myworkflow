from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import httpx
from pydantic import Field, HttpUrl

from ..registry import global_task_registry
from ..task_spec import TaskContext, TaskExecutionResult, TaskParameters


class HttpRequestParameters(TaskParameters):
    """Parameters for making HTTP requests."""

    url: HttpUrl = Field(..., description="目标URL")
    method: str = Field(default="GET", description="HTTP方法 (GET, POST, PUT, DELETE等)")
    headers: Optional[Dict[str, str]] = Field(default=None, description="请求头")
    params: Optional[Dict[str, Any]] = Field(default=None, description="URL查询参数")
    json_data: Optional[Dict[str, Any]] = Field(default=None, description="JSON请求体")
    form_data: Optional[Dict[str, str]] = Field(default=None, description="表单数据")
    timeout: float = Field(default=30.0, description="请求超时时间（秒）")
    follow_redirects: bool = Field(default=True, description="是否跟随重定向")


@global_task_registry.task(
    name="http_request",
    description="Make HTTP requests and return response data",
    parameters_model=HttpRequestParameters,
)
def http_request_task(context: TaskContext, params: HttpRequestParameters) -> TaskExecutionResult:
    try:
        with httpx.Client(timeout=params.timeout, follow_redirects=params.follow_redirects) as client:
            response = client.request(
                method=params.method.upper(),
                url=str(params.url),
                headers=params.headers,
                params=params.params,
                json=params.json_data,
                data=params.form_data,
            )
            
            # 尝试解析JSON响应
            try:
                response_json = response.json()
            except (json.JSONDecodeError, ValueError):
                response_json = None
            
            context.logger.info("HTTP %s %s -> %d", params.method.upper(), params.url, response.status_code)
            
            return TaskExecutionResult(
                success=response.is_success,
                message=f"HTTP {response.status_code}" if not response.is_success else None,
                data={
                    "status_code": response.status_code,
                    "headers": dict(response.headers),
                    "text": response.text,
                    "json": response_json,
                    "url": str(response.url),
                    "encoding": response.encoding,
                },
            )
    except Exception as e:
        context.logger.error("HTTP request failed: %s", str(e))
        return TaskExecutionResult(
            success=False,
            message=f"HTTP request failed: {str(e)}",
            data={"error": str(e)},
        )


class DownloadFileParameters(TaskParameters):
    """Parameters for downloading files from URLs."""

    url: HttpUrl = Field(..., description="下载文件的URL")
    destination: Path = Field(..., description="保存文件的本地路径")
    headers: Optional[Dict[str, str]] = Field(default=None, description="请求头")
    timeout: float = Field(default=300.0, description="下载超时时间（秒）")
    overwrite: bool = Field(default=True, description="是否覆盖已存在的文件")
    chunk_size: int = Field(default=8192, description="下载块大小（字节）")


@global_task_registry.task(
    name="download_file",
    description="Download a file from URL to local path",
    parameters_model=DownloadFileParameters,
)
def download_file_task(context: TaskContext, params: DownloadFileParameters) -> TaskExecutionResult:
    if params.destination.exists() and not params.overwrite:
        return TaskExecutionResult(
            success=False,
            message=f"Destination file already exists: {params.destination}",
        )
    
    try:
        # 确保目标目录存在
        params.destination.parent.mkdir(parents=True, exist_ok=True)
        
        with httpx.stream("GET", str(params.url), headers=params.headers, timeout=params.timeout) as response:
            response.raise_for_status()
            
            total_size = int(response.headers.get("content-length", 0))
            downloaded_size = 0
            
            with params.destination.open("wb") as f:
                for chunk in response.iter_bytes(chunk_size=params.chunk_size):
                    f.write(chunk)
                    downloaded_size += len(chunk)
            
            context.logger.info("Downloaded %s -> %s (%d bytes)", params.url, params.destination, downloaded_size)
            
            return TaskExecutionResult(
                success=True,
                data={
                    "url": str(params.url),
                    "destination": str(params.destination),
                    "size": downloaded_size,
                    "total_size": total_size,
                    "content_type": response.headers.get("content-type"),
                },
            )
    except Exception as e:
        context.logger.error("Download failed: %s", str(e))
        return TaskExecutionResult(
            success=False,
            message=f"Download failed: {str(e)}",
            data={"error": str(e)},
        )


class CheckUrlParameters(TaskParameters):
    """Parameters for checking URL availability."""

    url: HttpUrl = Field(..., description="要检查的URL")
    method: str = Field(default="HEAD", description="检查方法 (HEAD, GET)")
    timeout: float = Field(default=10.0, description="检查超时时间（秒）")
    expected_status: Optional[int] = Field(default=None, description="期望的HTTP状态码")


@global_task_registry.task(
    name="check_url",
    description="Check if a URL is accessible and optionally validate status code",
    parameters_model=CheckUrlParameters,
)
def check_url_task(context: TaskContext, params: CheckUrlParameters) -> TaskExecutionResult:
    try:
        with httpx.Client(timeout=params.timeout) as client:
            response = client.request(method=params.method.upper(), url=str(params.url))
            
            is_accessible = response.is_success
            status_matches = params.expected_status is None or response.status_code == params.expected_status
            
            success = is_accessible and status_matches
            
            context.logger.info("URL check %s -> %d (accessible: %s)", params.url, response.status_code, is_accessible)
            
            return TaskExecutionResult(
                success=success,
                message=None if success else f"URL check failed: status {response.status_code}",
                data={
                    "url": str(params.url),
                    "status_code": response.status_code,
                    "accessible": is_accessible,
                    "status_matches": status_matches,
                    "response_time": response.elapsed.total_seconds(),
                },
            )
    except Exception as e:
        context.logger.error("URL check failed: %s", str(e))
        return TaskExecutionResult(
            success=False,
            message=f"URL check failed: {str(e)}",
            data={"error": str(e)},
        )