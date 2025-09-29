# MyWorkflow CLI

A modern Typer-based workflow command-line tool that orchestrates daily automations, integrates LLM-based intent parsing, LangGraph workflows, MCP tooling, and event-driven triggers.

## 📚 Documentation

- [Architecture Design](docs/architecture.md) - System architecture and module design
- [Core Concepts](docs/concepts.md) - Task and workflow concepts with development guide
- [User Guide](docs/user-guide.md) - End-user configuration and usage guide
- [Developer Guide](docs/developer-guide.md) - Development and customization guide
- [Feature Demo](docs/FEATURE_DEMO.md) - Interactive CLI features showcase

## Getting Started

```bash
uv sync
cp .env.example .env  # update the values inside
uv run myworkflow --help  # use `uv run mw` or `.venv/bin/mw` inside the project
```

To have a global `mw` command, install via `pipx` (see below). Populate `.env` with your credentials and configuration. Example entries (all optional—without an API key the CLI falls back to rule-based intent parsing):

```env
MYWORKFLOW_LLM_API_KEY=sk-...
MYWORKFLOW_LLM_MODEL=deepseek-chat
MYWORKFLOW_LLM_BASE_URL=https://api.deepseek.com/v1
MYWORKFLOW_MCP_CONFIG=./configs/mcp-config.json
MYWORKFLOW_CONFIG_FILE=./configs/app_config.json
```

The sample MCP configuration in `configs/mcp-config.example.json` follows the latest
[`mcp-use`](https://github.com/mcp-use/mcp-use) documentation. Copy it to the path
referenced by `MYWORKFLOW_MCP_CONFIG` and customise the servers you need.

## Configuration Management

Initialize configuration files automatically:

```bash
# Initialize all configuration files
uv run myworkflow config init

# Check configuration status
uv run myworkflow config status

# Auto-initialize missing configs only
uv run myworkflow config auto-init
```

For workflow defaults (e.g., git log output path), copy `configs/app_config.example.json`
to `configs/app_config.json` (or your own location) and point `MYWORKFLOW_CONFIG_FILE`
to it. CLI commands read these defaults automatically.

Additional usage notes are documented in `docs/使用指南.md`, while developer-facing
guidance lives in `docs/开发指南.md`.

### Global installation with pipx

```bash
pipx install --include-deps .
```

After installation, use the short command:

```bash
mw            # launches interactive shell (global)
mw task list  # standard Typer subcommands remain available
```

Interactive shell tips:

- **Enhanced Command Selection**: Hit `/` to enter interactive command selector
  - Use ↑↓ arrow keys to navigate through available commands
  - Press `Tab` to fill in the selected command (without executing)
  - Press `Enter` to execute the filled command
  - Press `Esc` to cancel command selection
- Prefix commands with `/` to run CLI subcommands, e.g., `/task list`, `/workflow run`
- Enter natural language directly (e.g., `执行 echo 输出你好`) to trigger the interpret workflow with auto-execute
- Hit `/` alone to display available slash commands with interactive selection

## Key Features

- Modern CLI powered by Typer
- **Enhanced Interactive Shell**: Beautiful UI with interactive command selection
- Task registry with Pydantic validation and LangGraph workflows
- Natural language intent parsing via DeepSeek (OpenAI-compatible) or rule-based fallback
- Optional MCP tool execution using `mcp-use`
- Reusable Git and filesystem tasks for composing custom automations
- File system event automation via `watchdog`

## Example Usage

### Basic Commands
```bash
uv run myworkflow task list
uv run myworkflow task run echo -p text="Hello"
uv run myworkflow interpret "Run echo with text hello" --execute
uv run myworkflow workflow run echo shell --parameters workflow.json
uv run myworkflow task run git_log_analysis --repository-path . --format oneline
uv run myworkflow events watch --path .
```

### Interactive Shell with Enhanced Command Selection

Launch the interactive shell:
```bash
uv run mw
# or directly
mw
```

**Interactive Command Selection:**
1. Type `/` to enter command selector
2. Use ↑↓ arrow keys to navigate through commands
3. Press `Tab` to fill selected command (without executing)
4. Add parameters as needed
5. Press `Enter` to execute

**Example interaction flow:**
```
╭─[MyWorkflow]
╰─➤ /                    # Enter command selector
# Command selector opens with categorized commands
# Navigate with ↑↓, select with Tab
╭─[MyWorkflow]
╰─➤ /task run            # Command filled, ready for parameters
╭─[MyWorkflow]
╰─➤ /task run echo -p text="Hello World"
# Press Enter to execute
```

Create `workflow.json` containing per-task parameters:

```json
{
  "echo": {"text": "Hello"},
  "shell": {"command": ["echo", "World"]}
}
```

When using MCP tooling, ensure the config file lists the MCP servers under the
`mcpServers` key as described in the upstream README.
