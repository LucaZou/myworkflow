# MyWorkflow CLI （中文版）

一个基于 Typer 的现代化工作台 CLI，整合日常自动化流程，支持 LLM 意图解析、LangGraph 工作流调度、MCP 工具调用以及事件驱动触发。

## 快速开始

```bash
uv sync
uv run myworkflow --help
```

## 核心能力

- 现代 CLI：基于 Typer，自动生成帮助、类型提示与补全
- 任务注册中心：借助 Pydantic 校验输入，LangGraph 负责工作流编排
- 自然语言入口：支持 OpenAI Chat Completions，也提供规则匹配回退
- MCP 集成：通过 `mcp-use` 客户端执行外部工具
- 事件监听：结合 `watchdog` 监控文件系统事件并触发任务

## 使用示例

列出所有任务：

```bash
uv run myworkflow task list
```

执行回显任务：

```bash
uv run myworkflow task run echo -p text="你好，世界"
```

自然语言解释并执行：

```bash
uv run myworkflow interpret "执行 echo 输出你好" --execute --auto-confirm
```

串行工作流示例：

```bash
uv run myworkflow workflow run echo shell --parameters workflow.json
```

`workflow.json` 示例：

```json
{
  "echo": {"text": "你好"},
  "shell": {"command": ["echo", "工作流执行完成"]}
}
```

文件事件监听：

```bash
uv run myworkflow events watch --path .
```

## 环境配置

```bash
export OPENAI_API_KEY="sk-..."
export MYWORKFLOW_OPENAI_MODEL="gpt-4o-mini"
```

如需启用 MCP 工具，请参考 `mcp-use` 官方文档配置运行环境。

