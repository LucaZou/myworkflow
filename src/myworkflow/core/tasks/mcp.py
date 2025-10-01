from __future__ import annotations

from typing import Any, Dict, List

from pydantic import Field

from ..registry import global_task_registry
from ..task_spec import TaskContext, TaskExecutionResult, TaskParameters
from ...integrations.mcp import MCPIntegrationError, MCPToolRunner


class MCPListServersParameters(TaskParameters):
    """Parameters for listing configured MCP servers."""

    pass


class MCPListToolsParameters(TaskParameters):
    """Parameters for listing tools exposed by a server."""

    server_name: str = Field(..., description="MCP服务器名称")
    refresh: bool = Field(default=False, description="是否刷新工具缓存")


class MCPCallToolParameters(TaskParameters):
    """Parameters required to invoke an MCP tool."""

    server_name: str = Field(..., description="MCP服务器名称")
    tool_name: str = Field(..., description="MCP工具名称")
    arguments: Dict[str, Any] = Field(default_factory=dict, description="调用参数")


def _require_runner(context: TaskContext) -> MCPToolRunner:
    runner = getattr(context, "mcp_client", None)
    if runner is None:
        raise MCPIntegrationError("MCP integration is not configured. Please provide MYWORKFLOW_MCP_CONFIG.")
    return runner


@global_task_registry.task(
    name="mcp.list_servers",
    description="List configured MCP servers",
    parameters_model=MCPListServersParameters,
)
def list_mcp_servers(context: TaskContext, params: MCPListServersParameters) -> TaskExecutionResult:
    """Enumerate all configured MCP servers."""

    try:
        runner = _require_runner(context)
        servers = list(runner.list_servers())
    except MCPIntegrationError as exc:
        context.logger.error("MCP server listing failed: %s", exc)
        return TaskExecutionResult(success=False, message=str(exc))
    except Exception as exc:  # noqa: BLE001
        context.logger.error("Unexpected MCP list servers failure: %s", exc)
        return TaskExecutionResult(success=False, message=f"Unexpected MCP error: {exc}")

    return TaskExecutionResult(success=True, data={"servers": servers})


@global_task_registry.task(
    name="mcp.list_tools",
    description="List available tools for an MCP server",
    parameters_model=MCPListToolsParameters,
)
def list_mcp_tools(context: TaskContext, params: MCPListToolsParameters) -> TaskExecutionResult:
    """Enumerate tools exposed by an MCP server."""

    try:
        runner = _require_runner(context)
        tools = runner.list_tools(params.server_name, refresh=params.refresh)
    except MCPIntegrationError as exc:
        context.logger.error("MCP tool listing failed: %s", exc)
        return TaskExecutionResult(success=False, message=str(exc))
    except Exception as exc:  # noqa: BLE001
        context.logger.error("Unexpected MCP list tools failure: %s", exc)
        return TaskExecutionResult(success=False, message=f"Unexpected MCP error: {exc}")

    tool_data: List[Dict[str, Any]] = [
        {
            "server": summary.server,
            "name": summary.name,
            "title": summary.title,
            "description": summary.description,
            "input_schema": summary.input_schema,
            "output_schema": summary.output_schema,
        }
        for summary in tools
    ]

    return TaskExecutionResult(success=True, data={"tools": tool_data})


@global_task_registry.task(
    name="mcp.call_tool",
    description="Invoke a tool hosted by an MCP server",
    parameters_model=MCPCallToolParameters,
)
def call_mcp_tool(context: TaskContext, params: MCPCallToolParameters) -> TaskExecutionResult:
    """Invoke the specified MCP tool and return its result."""

    try:
        runner = _require_runner(context)
        result = runner.call_tool(params.server_name, params.tool_name, params.arguments)
    except MCPIntegrationError as exc:
        context.logger.error("MCP tool execution failed: %s", exc)
        return TaskExecutionResult(success=False, message=str(exc))
    except Exception as exc:  # noqa: BLE001
        context.logger.error("Unexpected MCP tool failure: %s", exc)
        return TaskExecutionResult(success=False, message=f"Unexpected MCP error: {exc}")

    return TaskExecutionResult(success=True, data=result)


__all__ = [
    "MCPCallToolParameters",
    "MCPListServersParameters",
    "MCPListToolsParameters",
    "call_mcp_tool",
    "list_mcp_servers",
    "list_mcp_tools",
]
