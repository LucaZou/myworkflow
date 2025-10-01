from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Coroutine, Dict, Iterable, Mapping, Optional

try:  # pragma: no cover - optional dependency
    from mcp_use import MCPClient
    from mcp_use.session import MCPSession
except ImportError:  # pragma: no cover - optional dependency
    MCPClient = None  # type: ignore[assignment]
    MCPSession = None  # type: ignore[assignment]

try:  # pragma: no cover - optional dependency
    from mcp.types import CallToolResult, Tool
except ImportError:  # pragma: no cover - optional dependency
    CallToolResult = Any  # type: ignore[assignment]
    Tool = Any  # type: ignore[assignment]


LOGGER_NAME = "myworkflow.integrations.mcp"


class MCPIntegrationError(RuntimeError):
    """Raised when MCP actions cannot be performed.

    指示 MCP 客户端不可用或调用失败，提醒上层处理。
    """


@dataclass(slots=True)
class MCPToolSummary:
    """Lightweight view describing an MCP tool.

    表示 MCP 工具的精简信息，方便在 CLI 或任务中展示。
    """

    server: str
    name: str
    title: Optional[str] = None
    description: Optional[str] = None
    input_schema: Optional[Dict[str, Any]] = None
    output_schema: Optional[Dict[str, Any]] = None


@dataclass(slots=True)
class MCPToolCall:
    """Container describing an MCP tool invocation request.

    封装一次 MCP 工具调用所需的服务器、工具名称与参数。
    """

    server_name: str
    tool_name: str
    arguments: Dict[str, Any] = field(default_factory=dict)


class MCPToolRunner:
    """High-level helper around the official `mcp-use` client.

    基于 `mcp-use` 官方客户端构建的高层封装，负责配置加载、会话管理、
    工具枚举以及调用，确保外部 MCP 工具能够无缝集成到应用。
    """

    def __init__(
        self,
        *,
        config_path: Optional[Path] = None,
        config: Optional[Mapping[str, Any]] = None,
        sandbox: bool = False,
        sandbox_options: Optional[Mapping[str, Any]] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        if MCPClient is None or MCPSession is None:
            raise MCPIntegrationError(
                "mcp-use is not installed. Install the optional dependency to enable MCP tooling."
            )

        if config_path and config:
            raise MCPIntegrationError("Provide either config_path or config, not both")

        self.logger = logger or logging.getLogger(LOGGER_NAME)
        self._config_path = Path(config_path) if config_path else None
        self._raw_config = self._load_config(self._config_path, config)
        self._sandbox = sandbox
        self._sandbox_options = sandbox_options
        self._client = self._build_client()
        self._tool_cache: Dict[str, list[MCPToolSummary]] = {}
        self._session_locks: Dict[str, asyncio.Lock] = {}

    # ------------------------------------------------------------------
    # Configuration & client lifecycle
    # ------------------------------------------------------------------
    def _load_config(
        self,
        config_path: Optional[Path],
        inline_config: Optional[Mapping[str, Any]],
    ) -> Dict[str, Any]:
        if config_path:
            if not config_path.exists():
                raise MCPIntegrationError(f"MCP config file not found: {config_path}")
            try:
                return json.loads(config_path.read_text())
            except json.JSONDecodeError as exc:  # noqa: BLE001 - bubble up with context
                raise MCPIntegrationError(f"invalid MCP config JSON: {exc}") from exc

        if inline_config is not None:
            return dict(inline_config)

        raise MCPIntegrationError(
            "MCP configuration is missing. Provide MYWORKFLOW_MCP_CONFIG in your .env file or pass config explicitly."
        )

    def _build_client(self) -> MCPClient:
        assert MCPClient is not None  # For type-checkers

        try:
            if hasattr(MCPClient, "from_dict"):
                return MCPClient.from_dict(  # type: ignore[call-arg]
                    dict(self._raw_config),
                    sandbox=self._sandbox,
                    sandbox_options=self._sandbox_options,
                )
        except Exception as exc:  # noqa: BLE001
            self.logger.debug("MCPClient.from_dict failed, falling back to direct constructor: %s", exc)

        try:
            return MCPClient(  # type: ignore[call-arg]
                config=dict(self._raw_config),
                sandbox=self._sandbox,
                sandbox_options=self._sandbox_options,
            )
        except Exception as exc:  # noqa: BLE001
            raise MCPIntegrationError(f"failed to instantiate MCP client: {exc}") from exc

    async def reload_async(self) -> None:
        """Reload MCP configuration and rebuild the underlying client.

        重新加载 MCP 配置并重建客户端实例，便于动态更新服务器定义。
        """

        if not self._config_path:
            raise MCPIntegrationError("Cannot reload MCP configuration without a config_path")

        await self.shutdown_async()
        self._raw_config = self._load_config(self._config_path, None)
        self._client = self._build_client()
        self._tool_cache.clear()

    def reload(self) -> None:
        self._run_sync(self.reload_async())

    # ------------------------------------------------------------------
    # Session helpers
    # ------------------------------------------------------------------
    async def _ensure_session(self, server_name: str) -> MCPSession:
        assert MCPSession is not None  # For type-checkers

        lock = self._session_locks.setdefault(server_name, asyncio.Lock())
        async with lock:
            try:
                session = self._client.get_session(server_name)  # type: ignore[attr-defined]
            except Exception:
                session = None

            if session is None:
                self.logger.debug("Creating new MCP session for server '%s'", server_name)
                try:
                    session = await self._client.create_session(server_name)  # type: ignore[attr-defined]
                except ValueError as exc:
                    raise MCPIntegrationError(f"Server '{server_name}' not found in MCP config") from exc
                except Exception as exc:  # noqa: BLE001
                    raise MCPIntegrationError(f"failed to create MCP session for '{server_name}': {exc}") from exc

            if session is None:
                raise MCPIntegrationError(
                    f"failed to obtain MCP session for '{server_name}'. Check MCP configuration and server availability."
                )

            # Ensure connection is alive before returning
            if not session.is_connected:  # type: ignore[union-attr]
                self.logger.debug("Reconnecting MCP session for server '%s'", server_name)
                try:
                    await session.connect()  # type: ignore[union-attr]
                except Exception as exc:  # noqa: BLE001
                    raise MCPIntegrationError(f"failed to connect MCP session for '{server_name}': {exc}") from exc

            if getattr(session, "session_info", None) is None:
                try:
                    await session.initialize()  # type: ignore[union-attr]
                except Exception as exc:  # noqa: BLE001
                    raise MCPIntegrationError(f"failed to initialize MCP session for '{server_name}': {exc}") from exc

            return session

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def list_servers(self) -> Iterable[str]:
        """Return the configured MCP server names."""

        try:
            return tuple(self._client.get_server_names())  # type: ignore[attr-defined]
        except Exception as exc:  # noqa: BLE001
            raise MCPIntegrationError(f"failed to list MCP servers: {exc}") from exc

    async def list_tools_async(self, server_name: str, *, refresh: bool = False) -> list[MCPToolSummary]:
        if not refresh and server_name in self._tool_cache:
            return list(self._tool_cache[server_name])

        session = await self._ensure_session(server_name)
        try:
            tools = await session.list_tools()  # type: ignore[union-attr]
        except Exception as exc:  # noqa: BLE001
            raise MCPIntegrationError(f"failed to list tools from server '{server_name}': {exc}") from exc

        summaries = [self._summarise_tool(server_name, tool) for tool in tools]
        self._tool_cache[server_name] = summaries
        return list(summaries)

    def list_tools(self, server_name: str, *, refresh: bool = False) -> list[MCPToolSummary]:
        return self._run_sync(self.list_tools_async(server_name, refresh=refresh))

    async def call_tool_async(self, call: MCPToolCall) -> Dict[str, Any]:
        session = await self._ensure_session(call.server_name)
        arguments = call.arguments or {}

        try:
            result = await session.call_tool(call.tool_name, arguments)  # type: ignore[union-attr]
        except Exception as exc:  # noqa: BLE001
            raise MCPIntegrationError(
                f"failed to execute MCP tool '{call.tool_name}' on server '{call.server_name}': {exc}"
            ) from exc

        return self._normalise_result(result)

    def call_tool(self, server_name: str, tool_name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return self._run_sync(
            self.call_tool_async(MCPToolCall(server_name=server_name, tool_name=tool_name, arguments=arguments or {}))
        )

    async def shutdown_async(self) -> None:
        try:
            await self._client.close_all_sessions()  # type: ignore[attr-defined]
        except Exception as exc:  # noqa: BLE001
            self.logger.debug("Ignoring MCP shutdown error: %s", exc)
        finally:
            self._tool_cache.clear()
            self._session_locks.clear()

    def shutdown(self) -> None:
        try:
            self._run_sync(self.shutdown_async())
        except MCPIntegrationError:
            # Already running inside event loop; best effort to log and continue.
            self.logger.debug("Skipped synchronous MCP shutdown because event loop is active")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _summarise_tool(self, server_name: str, tool: Tool) -> MCPToolSummary:
        data: Dict[str, Any]
        if hasattr(tool, "model_dump"):
            data = tool.model_dump()
        elif isinstance(tool, dict):
            data = dict(tool)
        else:
            data = {"name": getattr(tool, "name", "unknown")}

        return MCPToolSummary(
            server=server_name,
            name=(data.get("name") or getattr(tool, "name", "unknown")),
            title=data.get("title"),
            description=data.get("description"),
            input_schema=data.get("inputSchema"),
            output_schema=data.get("outputSchema"),
        )

    def _normalise_result(self, result: CallToolResult | Dict[str, Any] | Any) -> Dict[str, Any]:
        if hasattr(result, "model_dump"):
            return result.model_dump()  # type: ignore[call-arg]
        if isinstance(result, dict):
            return result
        return {"result": result}

    def _run_sync(self, coro: Coroutine[Any, Any, Any]) -> Any:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(coro)
        raise MCPIntegrationError(
            "Cannot execute synchronous MCP operation inside an active event loop; use the async variant instead."
        )


__all__ = [
    "MCPIntegrationError",
    "MCPToolCall",
    "MCPToolRunner",
    "MCPToolSummary",
]
