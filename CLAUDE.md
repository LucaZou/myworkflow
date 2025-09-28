# CLAUDE.md
Use Chinese when you answer.
This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

MyWorkflow CLI is a Python-based workflow orchestration tool that integrates daily task automation with LLM-based intent parsing, LangGraph workflows, MCP tooling, and event-driven triggers.

## Development Commands

### Environment Setup
```bash
uv sync                    # Install dependencies and create virtual environment
cp .env.example .env      # Create environment configuration file
```

### Running the Application
```bash
uv run myworkflow --help              # Run main CLI command
uv run mw                            # Alternative entry point
uv run myworkflow --log-level DEBUG  # Run with debug logging
```

### Package Management
```bash
pipx install --include-deps .        # Install globally with pipx
```

### Development Testing
```bash
python3 -m compileall src            # Syntax check all Python files
```

## Architecture Overview

### Core Module Structure
- **src/myworkflow/core/**: Core functionality
  - `task_spec.py`: Task specification and validation using Pydantic
  - `registry.py`: Task registry for managing TaskSpec definitions
  - `workflow.py`: LangGraph-based workflow orchestration
  - `config.py`: Settings management with environment variable loading
  - `tasks/`: Built-in task implementations (common, file_ops, git_ops)

- **src/myworkflow/cli/**: CLI interface
  - `main.py`: Main Typer application with command groups
  - `interactive.py`: Interactive shell with natural language support
  - `entry.py`: Global command entry point

- **src/myworkflow/integrations/**: External integrations
  - `llm.py`: LLM client for intent parsing (DeepSeek/OpenAI compatible)
  - `mcp.py`: Model Context Protocol integration

- **src/myworkflow/workflows/**: Workflow implementations
  - `git.py`: Git-specific workflow implementations

### Key Design Patterns
1. **Task Registration**: Use `@global_task_registry.task()` decorator for registering tasks
2. **Task Parameters**: Define using Pydantic models inheriting from `TaskParameters`
3. **Workflow Building**: Use `WorkflowStep` with LangGraph for DAG execution
4. **Configuration**: Environment variables + JSON config files for defaults

## Configuration Files

### Environment Variables (.env)
```env
MYWORKFLOW_LLM_API_KEY=sk-...                    # Optional: LLM API key
MYWORKFLOW_LLM_MODEL=deepseek-chat               # LLM model
MYWORKFLOW_LLM_BASE_URL=https://api.deepseek.com/v1  # LLM endpoint
MYWORKFLOW_MCP_CONFIG=./configs/mcp-config.json  # MCP configuration
MYWORKFLOW_CONFIG_FILE=./configs/app_config.json # App configuration
```

### Configuration Templates (copy .example files)
- `configs/app_config.json`: Workflow defaults and settings
- `configs/mcp-config.json`: MCP server configurations
- `configs/workflow.json`: Workflow parameter definitions

## Task Development

### Creating a New Task
1. Define parameters model inheriting from `TaskParameters`
2. Create task function with signature `(TaskContext, params) -> TaskExecutionResult`
3. Register using `@global_task_registry.task()` decorator
4. Import module in `core/tasks/__init__.py` to ensure registration

### Example Task Structure
```python
class MyTaskParameters(TaskParameters):
    param1: str
    param2: Optional[int] = None

@global_task_registry.task(
    name="my_task",
    description="Task description",
    parameters_model=MyTaskParameters,
)
def my_task(context: TaskContext, params: MyTaskParameters) -> TaskExecutionResult:
    # Task implementation
    return TaskExecutionResult(success=True, data={"result": "value"})
```

## Workflow Development

### Building Workflows
1. Create builder function in `src/myworkflow/workflows/`
2. Return `WorkflowStep` dictionary and parameters mapping
3. Register CLI command in `src/myworkflow/cli/main.py`
4. Add configuration defaults to `configs/app_config.json` if needed

## Interactive Shell Usage

- Prefix commands with `/` to run CLI subcommands: `/task list`
- Enter natural language directly for intent parsing: `execute echo hello`
- Hit `/` alone to display available slash commands

## Important Notes

- **No test infrastructure**: Project currently lacks testing framework
- **No linting/formatting**: No code quality tools configured
- **Python 3.12+ required**: Uses modern Python features
- **uv package manager**: Uses `uv` instead of traditional pip/requirements.txt
- **Fallback behavior**: LLM and MCP integrations have graceful fallbacks when not configured