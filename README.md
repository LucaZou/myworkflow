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
MYWORKFLOW_MCP_CONFIG=./.myworkflow/mcp_config.json
MYWORKFLOW_CONFIG_FILE=./.myworkflow/app_config.json
```

Configuration files are now managed in the `.myworkflow/` directory for better organization:

```
.myworkflow/
├── app_config.json      # Application configuration
├── mcp_config.json      # MCP server configuration
└── workflows/           # Workflow definitions directory
    ├── git-log-notify.json
    ├── multi-branch-git-log.json
    └── custom_workflow.json
```

The MCP configuration follows the latest [`mcp-use`](https://github.com/mcp-use/mcp-use) documentation format.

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

## Workflow Template Initialization

Quickly create new workflows from templates or custom task lists:

```bash
# List available workflow templates
uv run myworkflow workflow-init list-templates

# List available tasks for custom workflows
uv run myworkflow workflow-init list-tasks

# View template details
uv run myworkflow workflow-init template-info simple_sequence

# Initialize workflow from template
uv run myworkflow workflow-init init --template simple_sequence --name my-workflow

# Create custom workflow with specific tasks
uv run myworkflow workflow-init init --name custom-workflow --tasks echo,shell,git_command

# Check workflow directory status
uv run myworkflow workflow-init status
```

Available templates:
- **simple_sequence**: Basic sequential execution workflow
- **git_workflow**: Git operations workflow template  
- **file_processing**: File processing workflow template

For workflow defaults (e.g., git log output path), the application configuration is now stored in `.myworkflow/app_config.json` and automatically loaded by CLI commands.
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

- **Command Palette (`/`)**: Use ↑↓ to browse, press `Tab` to insert the highlighted command (no auto-run), `Enter` to execute, `Esc` to cancel.
- **Context-aware completion**: After choosing a command that needs parameters (e.g. `/task run`), the shell lists all valid task/workflow/template names; keep using ↑↓/`Tab` to complete parameters, type to filter.
- **Slash shortcuts**: Prefix any Typer command with `/` (`/task list`, `/workflow run-by-name`), or type natural language (`执行 echo 输出你好`) to invoke the interpret flow directly.
- **Live status & hints**: Commands render success/error states with guidance on how to fix typos (e.g. closest task names) and show spinner feedback while long-running workflows execute.

Command-line UX enhancements:

- All Typer commands (e.g. `myworkflow task run`, `myworkflow workflow info`) include autocompletion for task/workflow/template names—press `Tab` twice in most terminals to explore options.
- When a supplied task/workflow/template is missing, the CLI now suggests the closest matches and points out follow-up commands (such as `myworkflow task list`).
- Long-running operations (task execution, workflow runs, template initialization) surface progress spinners and timing summaries so you always know what the CLI is doing.

## Key Features

- Modern CLI powered by Typer
- **Enhanced Interactive Shell**: Command palette, contextual autocompletion, and live execution status feedback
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
uv run myworkflow events watch --path .
```

### Workflow Management

List all available workflows:

```bash
uv run myworkflow workflow list
```

View workflow details:

```bash
uv run myworkflow workflow info git_log_notify
```

Execute workflow by name:

```bash
uv run myworkflow workflow run-by-name git_log_notify
uv run myworkflow workflow run-by-name multi_branch_git_log
```

Sequential workflow example (traditional approach):

```bash
uv run myworkflow workflow run echo shell --parameters workflow.json
```

Export Git commit history:

```bash
uv run myworkflow task run git_log_analysis --repository-path . --format oneline
```

### Workflow Configuration Files

The new workflow configuration format supports rich metadata and step definitions. Place configuration files in the `.myworkflow/workflows/` directory:

**Important Note**: Parameter names in workflows must exactly match the Pydantic model fields of the tasks. For example:
- `echo` task requires `text` parameter
- `shell` task requires `command` parameter  
- `read_file` task requires `path` parameter
- `write_file` task requires `file_path` and `content` parameters

If parameter names don't match, workflow execution will fail. Use `uv run myworkflow task list` to see all available tasks and their parameter requirements.

```json
{
  "name": "git_log_notify",
  "version": "1.0.0",
  "description": "Get Git log and send desktop notification",
  "author": "MyWorkflow",
  "tags": ["git", "notification", "log"],
  "entry_step": "git_command",
  "steps": {
    "git_command": {
      "task": "git_command",
      "description": "Get the last 10 Git commit logs",
      "next": "write_file",
      "parameters": {
        "command": "log",
        "args": ["--oneline", "-10"]
      }
    },
    "write_file": {
      "task": "write_file",
      "description": "Save Git log to temporary file",
      "next": "desktop_notification",
      "parameters": {
        "file_path": "/tmp/git-log.txt",
        "content": "{{git_command.output}}",
        "mode": "w"
      }
    },
    "desktop_notification": {
      "task": "desktop_notification",
      "description": "Send desktop notification with Git log content",
      "parameters": {
        "title": "Git Log Complete",
        "message": "Git log saved to /tmp/git-log.txt\n{{git_command.output}}"
      }
    }
  },
  "timeout": 300,
  "environment": {},
  "variables": {},
  "metadata": {}
}
```

Traditional `workflow.json` parameter file example:

```json
{
  "echo": {"text": "Hello"},
  "shell": {"command": ["echo", "World"]}
}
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

# Workflow related commands
╭─[MyWorkflow]
╰─➤ /workflow list       # List all workflows
╭─[MyWorkflow]
╰─➤ /workflow info git_log_notify  # View workflow details
╭─[MyWorkflow]
╰─➤ /workflow run-by-name git_log_notify  # Execute workflow

# Workflow initialization commands
╭─[MyWorkflow]
╰─➤ /workflow-init list-templates  # List available templates
╭─[MyWorkflow]
╰─➤ /workflow-init init --template simple_sequence --name test  # Create from template
```

Create traditional `workflow.json` containing per-task parameters:

```json
{
  "echo": {"text": "Hello"},
  "shell": {"command": ["echo", "World"]}
}
```

When using MCP tooling, ensure the `.myworkflow/mcp_config.json` file lists the MCP servers under the
`mcpServers` key as described in the upstream README.
