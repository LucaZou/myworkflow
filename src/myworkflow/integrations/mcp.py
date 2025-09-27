from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Dict, Iterable, Optional

from ..core.task_spec import TaskExecutionResult, TaskParameters, TaskSpec

try:  # pragma: no cover - optional dependency
    from mcp_use.client import MCPClient  # type: ignore[attr-defined]
except ImportError:  # pragma: no cover - optional dependency
    try:
        from mcp_use import Client as MCPClient  # type: ignore[attr-defined]
    except ImportError:  # pragma: no cover - optional dependency
        MCPClient = None


class MCPIntegrationError(RuntimeError):
    """Raised when MCP actions cannot be performed.

    指示 MCP 客户端不可用或调用失败，提醒上层处理。
    """


@dataclass(slots=True)
class MCPToolCall:
    """Simple container describing an MCP tool invocation.

    描述一次 MCP 工具调用的名称与参数。
    """

    name: str
    arguments: Dict[str, Any]


class MCPToolRunner:
    """Thin wrapper around the official `mcp-use` client.

    对 `mcp-use` 官方客户端做轻量封装，提供同步调用接口。
    """

    def __init__(
        self,
        *,
        profile: Optional[str] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        if MCPClient is None:
            raise MCPIntegrationError(
                "mcp-use is not installed. Install the optional dependency to enable MCP tooling."
            )
        self.logger = logger or logging.getLogger("myworkflow.mcp")
        self.profile = profile
        self._client = MCPClient(profile=profile)  # type: ignore[call-arg]

    async def _ensure_connected(self) -> None:
        if hasattr(self._client, "connect"):
            await self._client.connect()

    async def list_tools_async(self) -> Iterable[str]:
        await self._ensure_connected()
        if hasattr(self._client, "list_tools"):
            tools = await self._client.list_tools()
            return [tool.name for tool in tools]
        raise MCPIntegrationError("mcp-use client does not expose list_tools API")

    async def run_tool_async(self, call: MCPToolCall) -> Any:
        await self._ensure_connected()
        if not hasattr(self._client, "run_tool"):
            raise MCPIntegrationError("mcp-use client does not expose run_tool API")
        return await self._client.run_tool(call.name, **call.arguments)

    def list_tools(self) -> Iterable[str]:
        """List available MCP tools synchronously.

        以同步方式返回可用工具名称，便于在 CLI 中快速展示。
        """

        return asyncio.run(self.list_tools_async())

    def run_tool(self, name: str, **arguments: Any) -> Any:
        """Execute an MCP tool synchronously.

        以同步方式触发工具执行，便于与任务系统对接。
        """

        return asyncio.run(self.run_tool_async(MCPToolCall(name=name, arguments=arguments)))


class MCPTask(TaskSpec[TaskParameters]):
    """Generic task that forwards execution to an MCP tool.

    通用任务封装，用于在工作流内直接调用 MCP 工具。
    """

    name = "mcp_tool"
    description = "Execute an MCP registered tool"

    def __init__(self, runner: MCPToolRunner) -> None:
        self.runner = runner

    class Parameters(TaskParameters):
        tool_name: str
        arguments: Dict[str, Any] = {}

    ParametersModel = Parameters

    def run(self, context, params):  # type: ignore[override]
        try:
            result = self.runner.run_tool(params.tool_name, **params.arguments)
            return TaskExecutionResult(success=True, data={"result": result})
        except MCPIntegrationError as exc:
            context.logger.error("MCP tool execution failed: %s", exc)
            return TaskExecutionResult(success=False, message=str(exc))
