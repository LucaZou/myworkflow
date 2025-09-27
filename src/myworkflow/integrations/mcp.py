from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from pathlib import Path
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
        config_path: Path | None = None,
        config: Dict[str, Any] | None = None,
        sandbox: bool | None = None,
        sandbox_options: Optional[Dict[str, Any]] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        if MCPClient is None:
            raise MCPIntegrationError(
                "mcp-use is not installed. Install the optional dependency to enable MCP tooling."
            )
        self.logger = logger or logging.getLogger("myworkflow.mcp")
        self._client = self._build_client(
            config_path=config_path,
            config=config,
            sandbox=sandbox,
            sandbox_options=sandbox_options,
        )

    def _build_client(
        self,
        *,
        config_path: Path | None,
        config: Dict[str, Any] | None,
        sandbox: bool | None,
        sandbox_options: Optional[Dict[str, Any]],
    ):
        """Instantiate MCP client using latest documented patterns.

        兼容文档推荐的 from_config_file / from_dict / 直接构造方式，优先
        使用配置文件或字典，确保工具注册信息完整。
        """

        if config_path and config:
            raise MCPIntegrationError("Provide either config_path or config, not both")

        if config_path:
            path = Path(config_path)
            if not path.exists():
                raise MCPIntegrationError(f"MCP config file not found: {path}")
            if hasattr(MCPClient, "from_config_file"):
                try:
                    return MCPClient.from_config_file(str(path))  # type: ignore[attr-defined]
                except Exception as exc:  # noqa: BLE001 - propagate with context
                    raise MCPIntegrationError(f"failed to load MCP config from file: {exc}") from exc
            try:
                config_data = json.loads(path.read_text())
            except json.JSONDecodeError as exc:
                raise MCPIntegrationError(f"invalid MCP config JSON: {exc}") from exc
            return self._build_client(
                config_path=None,
                config=config_data,
                sandbox=sandbox,
                sandbox_options=sandbox_options,
            )

        if not config:
            raise MCPIntegrationError(
                "MCP configuration is missing. Provide MYWORKFLOW_MCP_CONFIG in your .env file or pass config explicitly."
            )

        if hasattr(MCPClient, "from_dict"):
            try:
                return MCPClient.from_dict(config)  # type: ignore[attr-defined]
            except Exception as exc:  # noqa: BLE001
                raise MCPIntegrationError(f"failed to create MCP client from config: {exc}") from exc

        try:
            return MCPClient(config=config, sandbox=sandbox, sandbox_options=sandbox_options)  # type: ignore[call-arg]
        except TypeError:
            try:
                return MCPClient(config=config)  # type: ignore[call-arg]
            except Exception as exc:  # noqa: BLE001
                raise MCPIntegrationError(f"failed to instantiate MCP client: {exc}") from exc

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
