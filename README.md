# MyWorkflow CLI

A Typer-based workflow command-line tool that orchestrates daily automations, integrates LLM-based intent parsing, LangGraph workflows, MCP tooling, and event-driven triggers.

## Getting Started

```bash
uv sync
uv run myworkflow --help
```

## Key Features

- Modern CLI powered by Typer
- Task registry with Pydantic validation and LangGraph workflows
- Natural language intent parsing via OpenAI or rule-based fallback
- Optional MCP tool execution using `mcp-use`
- File system event automation via `watchdog`

## Example Usage

```bash
uv run myworkflow task list
uv run myworkflow task run echo -p text="Hello"
uv run myworkflow interpret "Run echo with text hello" --execute
uv run myworkflow workflow run echo shell --parameters workflow.json
uv run myworkflow events watch --path .
```

Create `workflow.json` containing per-task parameters:

```json
{
  "echo": {"text": "Hello"},
  "shell": {"command": ["echo", "World"]}
}
```

Configure OpenAI credentials via environment variables:

```bash
export OPENAI_API_KEY="sk-..."
export MYWORKFLOW_OPENAI_MODEL="gpt-4o-mini"
```

