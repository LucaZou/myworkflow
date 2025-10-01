# 开发者指南

本文档面向开发者，覆盖二次开发常见场景：环境准备、编写通用/定制任务、构建工作流，以及接入 LLM 与 MCP。

## 🛠️ 开发环境准备

### 系统要求
- Python 3.12+
- uv 包管理器
- Git

### 环境搭建

1. **克隆项目**：
   ```bash
   git clone https://github.com/your-org/myworkflow.git
   cd myworkflow
   ```

2. **安装依赖**：
   ```bash
   uv sync
   ```

3. **配置开发环境**：
   ```bash
   cp .env.example .env
   # 根据需要填写配置
   ```

4. **验证安装**：
   ```bash
   uv run myworkflow --help
   ```

### 开发工具

推荐的开发工具配置：

```bash
# 代码格式化
uv run ruff format .

# 代码检查
uv run ruff check .

# 类型检查
uv run mypy src/

# 运行测试
uv run pytest
```

## 📝 编写自定义任务

### 任务分类和组织

MyWorkflow 将任务分为两类：

1. **基础任务** (`src/myworkflow/core/tasks/`)：通用的、可重用的基础功能任务
2. **专业化任务** (`src/myworkflow/core/specialized_tasks/`)：复杂的、领域特定的高级任务

### 基础任务开发

基础任务适用于通用功能，放置在 `src/myworkflow/core/tasks/` 目录中：

```python
from myworkflow.core.task_spec import TaskParameters, TaskExecutionResult, TaskContext
from myworkflow.core.registry import global_task_registry
from pydantic import Field
from pathlib import Path

class MyTaskParameters(TaskParameters):
    input_text: str = Field(description="输入文本")
    repeat_count: int = Field(default=1, description="重复次数")
    output_file: Path | None = Field(default=None, description="输出文件路径")

@global_task_registry.task(
    name="my_custom_task",
    description="自定义任务示例",
    parameters_model=MyTaskParameters,
)
def my_custom_task(context: TaskContext, params: MyTaskParameters) -> TaskExecutionResult:
    """自定义任务实现"""
    result_text = params.input_text * params.repeat_count
    
    # 可选：写入文件
    if params.output_file:
        params.output_file.write_text(result_text)
    
    return TaskExecutionResult(
        success=True,
        data={
            "result": result_text,
            "length": len(result_text)
        },
        message=f"成功处理文本，重复 {params.repeat_count} 次"
    )
```

### 专业化任务开发

专业化任务适用于复杂的业务逻辑，放置在 `src/myworkflow/core/specialized_tasks/` 目录中：

```python
# src/myworkflow/core/specialized_tasks/advanced_analysis.py
from myworkflow.core.task_spec import TaskParameters, TaskExecutionResult, TaskContext
from myworkflow.core.registry import global_task_registry
from pydantic import Field
from pathlib import Path
from typing import List, Dict, Any

class AdvancedAnalysisParameters(TaskParameters):
    data_sources: List[Path] = Field(description="数据源路径列表")
    analysis_type: str = Field(description="分析类型")
    output_format: str = Field(default="json", description="输出格式")
    
    @field_validator('data_sources')
    @classmethod
    def validate_sources_exist(cls, v: List[Path]) -> List[Path]:
        for path in v:
            if not path.exists():
                raise ValueError(f"数据源不存在: {path}")
        return v

@global_task_registry.task(
    name="advanced_analysis",
    description="高级数据分析任务",
    parameters_model=AdvancedAnalysisParameters,
)
def advanced_analysis_task(
    context: TaskContext, 
    params: AdvancedAnalysisParameters
) -> TaskExecutionResult:
    """执行高级数据分析"""
    try:
        # 复杂的分析逻辑
        results = []
        for source in params.data_sources:
            analysis_result = _perform_analysis(source, params.analysis_type)
            results.append(analysis_result)
        
        # 合并结果
        final_result = _merge_analysis_results(results)
        
        return TaskExecutionResult(
            success=True,
            data=final_result,
            message=f"成功分析 {len(params.data_sources)} 个数据源"
        )
    
    except Exception as e:
        return TaskExecutionResult(
            success=False,
            error=str(e),
            message="分析过程中发生错误"
        )

def _perform_analysis(source: Path, analysis_type: str) -> Dict[str, Any]:
    """执行单个数据源的分析"""
    # 实现具体的分析逻辑
    pass

def _merge_analysis_results(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """合并多个分析结果"""
    # 实现结果合并逻辑
    pass
```

### 任务基础结构

所有任务都基于 `TaskSpec` 抽象类，使用装饰器注册到全局注册表：

```python
from myworkflow.core.task_spec import TaskParameters, TaskExecutionResult, TaskContext
from myworkflow.core.registry import global_task_registry
from pydantic import Field
from pathlib import Path

class MyTaskParameters(TaskParameters):
    input_text: str = Field(description="输入文本")
    repeat_count: int = Field(default=1, description="重复次数")
    output_file: Path | None = Field(default=None, description="输出文件路径")

@global_task_registry.task(
    name="my_custom_task",
    description="自定义任务示例",
    parameters_model=MyTaskParameters,
)
def my_custom_task(context: TaskContext, params: MyTaskParameters) -> TaskExecutionResult:
    \"\"\"自定义任务实现\"\"\"
    result_text = params.input_text * params.repeat_count
    
    # 可选：写入文件
    if params.output_file:
        params.output_file.write_text(result_text)
    
    return TaskExecutionResult(
        success=True,
        data={
            "result": result_text,
            "length": len(result_text)
        },
        message=f"成功处理文本，重复 {params.repeat_count} 次"
    )
```

### 任务开发最佳实践

#### 1. 参数模型设计

```python
class AdvancedTaskParameters(TaskParameters):
    # 必需参数
    source_path: Path = Field(description="源文件路径")
    
    # 可选参数带默认值
    target_path: Path | None = Field(default=None, description="目标路径")
    
    # 枚举类型
    mode: Literal["copy", "move", "link"] = Field(default="copy", description="操作模式")
    
    # 复杂验证
    batch_size: int = Field(default=100, ge=1, le=1000, description="批处理大小")
    
    # 自定义验证器
    @field_validator('source_path')
    @classmethod
    def validate_source_exists(cls, v: Path) -> Path:
        if not v.exists():
            raise ValueError(f"源路径不存在: {v}")
        return v
```

**重要提示**：工作流中的参数名称必须与任务的 Pydantic 模型字段完全匹配。例如：
- 如果任务参数模型定义了 `source_path` 字段，工作流配置中必须使用 `source_path` 而不是 `source` 或 `path`
- 参数类型也必须匹配，字符串参数不能传递数字值
- 使用 `uv run myworkflow task list` 查看所有任务的参数要求

#### 2. 错误处理

```python
@global_task_registry.task(
    name="robust_task",
    description="健壮的任务示例",
    parameters_model=RobustTaskParameters,
)
def robust_task(context: TaskContext, params: RobustTaskParameters) -> TaskExecutionResult:
    try:
        # 主要逻辑
        result = perform_operation(params)
        
        return TaskExecutionResult(
            success=True,
            data=result,
            message="操作成功完成"
        )
    
    except FileNotFoundError as e:
        return TaskExecutionResult(
            success=False,
            error=f"文件未找到: {e}",
            message="请检查文件路径是否正确"
        )
    
    except PermissionError as e:
        return TaskExecutionResult(
            success=False,
            error=f"权限不足: {e}",
            message="请检查文件权限"
        )
    
    except Exception as e:
        # 记录详细错误信息
        context.logger.exception("任务执行失败")
        return TaskExecutionResult(
            success=False,
            error=str(e),
            message="任务执行过程中发生未知错误"
        )
```

#### 3. 上下文使用

```python
def context_aware_task(context: TaskContext, params: TaskParameters) -> TaskExecutionResult:
    # 访问配置
    config = context.config
    
    # 使用日志
    context.logger.info("开始执行任务")
    
    # 缓存数据（在工作流中传递状态）
    context.cache["previous_result"] = "some_value"
    
    # 访问之前的结果
    if "previous_step_data" in context.cache:
        previous_data = context.cache["previous_step_data"]
    
    # 使用集成服务
    if context.llm_client:
        intent = context.llm_client.predict_intent("用户输入", [])
    
    return TaskExecutionResult(success=True, data={"status": "completed"})
```

### 任务注册和发现

#### 自动注册

在模块的 `__init__.py` 中导入任务以确保注册：

```python
# src/myworkflow/tasks/custom/__init__.py
from .my_tasks import my_custom_task, another_task

__all__ = ["my_custom_task", "another_task"]
```

#### 动态发现

```python
# 列出所有已注册的任务
from myworkflow.core.registry import global_task_registry

for task_name in global_task_registry.list_tasks():
    task_spec = global_task_registry.get_task(task_name)
    print(f"{task_name}: {task_spec.description}")
```

## 🔄 构建工作流

### 工作流定义

工作流使用 JSON 格式定义，支持 DAG 结构：

```json
{
  "name": "data_processing_workflow",
  "description": "数据处理工作流",
  "entry_step": "validate_input",
  "steps": {
    "validate_input": {
      "task_name": "validate_file",
      "parameters": {
        "path": "data/input.csv"
      },
      "next_steps": ["process_data"]
    },
    "process_data": {
      "task_name": "transform_data",
      "next_steps": ["save_result", "generate_report"]
    },
    "save_result": {
      "task_name": "write_file",
      "parameters": {
        "path": "data/output.csv"
      },
      "next_steps": []
    },
    "generate_report": {
      "task_name": "create_report",
      "next_steps": []
    }
  }
}
```

### 程序化构建工作流

工作流构建器位于 `src/myworkflow/core/builders/` 目录中，用于创建可重用的工作流定义：

```python
from myworkflow.core.workflow import WorkflowBuilder, WorkflowDefinition

def build_custom_workflow() -> WorkflowDefinition:
    """构建自定义工作流"""
    builder = WorkflowBuilder("custom_workflow")
    
    # 添加步骤
    builder.add_step(
        task_name="read_config",
        step_name="load_config",
        parameters={"path": "config.json"}
    )
    
    builder.add_step(
        task_name="process_data",
        step_name="transform",
        next_steps=["save_result"]
    )
    
    builder.add_step(
        task_name="write_file",
        step_name="save_result"
    )
    
    # 连接步骤
    builder.connect("load_config", "transform")
    
    return builder.build()

# 将构建器函数放在 src/myworkflow/core/builders/ 目录中
# 例如：src/myworkflow/core/builders/custom.py
```

### 工作流构建器最佳实践

1. **模块化组织**：将相关的工作流构建器放在同一个文件中
2. **参数化构建**：支持通过参数定制工作流行为
3. **文档完善**：为每个构建器函数提供清晰的文档说明

```python
# src/myworkflow/core/builders/data_processing.py
from myworkflow.core.workflow import WorkflowBuilder, WorkflowDefinition
from pathlib import Path

def build_data_processing_workflow(
    input_path: Path,
    output_path: Path,
    validation_enabled: bool = True
) -> WorkflowDefinition:
    """构建数据处理工作流
    
    Args:
        input_path: 输入数据路径
        output_path: 输出数据路径
        validation_enabled: 是否启用数据验证
    
    Returns:
        WorkflowDefinition: 工作流定义
    """
    builder = WorkflowBuilder("data_processing_workflow")
    
    if validation_enabled:
        builder.add_step(
            task_name="validate_file",
            step_name="validate_input",
            parameters={"path": str(input_path)},
            next_steps=["process_data"]
        )
        entry_step = "validate_input"
    else:
        entry_step = "process_data"
    
    builder.add_step(
        task_name="transform_data",
        step_name="process_data",
        parameters={"input_path": str(input_path)},
        next_steps=["save_result"]
    )
    
    builder.add_step(
        task_name="write_file",
        step_name="save_result",
        parameters={"path": str(output_path)}
    )
    
    return builder.build(entry_step=entry_step)
```

### 条件执行和分支

```python
def build_conditional_workflow() -> WorkflowDefinition:
    \"\"\"构建带条件的工作流\"\"\"
    builder = WorkflowBuilder("conditional_workflow")
    
    # 条件检查步骤
    builder.add_step(
        task_name="check_condition",
        step_name="condition_check"
    )
    
    # 分支A
    builder.add_step(
        task_name="branch_a_task",
        step_name="branch_a",
        condition=lambda context: context.cache.get("condition_result") == "A"
    )
    
    # 分支B
    builder.add_step(
        task_name="branch_b_task",
        step_name="branch_b",
        condition=lambda context: context.cache.get("condition_result") == "B"
    )
    
    # 连接
    builder.connect("condition_check", "branch_a")
    builder.connect("condition_check", "branch_b")
    
    return builder.build()
```

## 🤖 LLM 集成开发

### 内置 LLM 任务

- `llm.chat`：直接向当前配置的模型发送提示，可自定义 system prompt、采样温度、最大输出 tokens，并支持 JSON 输出模式；
- `llm.summarize`：针对长文本生成摘要，适合作为工作流步骤或内容处理管道中的辅助环节。

所有任务都会使用 `TaskContext.llm_client`，如果未配置 API Key 则自动回退到规则客户端，保证在开发环境也能顺畅调试。

### 自定义 LLM 客户端

```python
from myworkflow.integrations.llm import BaseLLMClient, IntentPrediction
import httpx

class CustomLLMClient(BaseLLMClient):
    \"\"\"自定义 LLM 客户端实现\"\"\"
    
    def __init__(self, api_key: str, base_url: str, model: str):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.client = httpx.Client()
    
    def predict_intent(self, text: str, available_tasks: list) -> IntentPrediction:
        \"\"\"预测用户意图\"\"\"
        # 构建提示词
        prompt = self._build_prompt(text, available_tasks)
        
        # 调用 LLM API
        response = self._call_api(prompt)
        
        # 解析响应
        return self._parse_response(response)
    
    def _build_prompt(self, text: str, tasks: list) -> str:
        task_list = "\\n".join([f"- {task.name}: {task.description}" for task in tasks])
        return f\"\"\"
        用户输入: {text}
        
        可用任务:
        {task_list}
        
        请分析用户意图并返回最匹配的任务名称和参数。
        \"\"\"
    
    def _call_api(self, prompt: str) -> dict:
        response = self.client.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.1
            }
        )
        return response.json()
    
    def _parse_response(self, response: dict) -> IntentPrediction:
        # 解析 LLM 响应，提取任务名称和参数
        content = response["choices"][0]["message"]["content"]
        # 实现解析逻辑...
        return IntentPrediction(
            task_name="extracted_task",
            parameters={"param": "value"},
            confidence=0.9
        )
```

### 意图解析增强

```python
from myworkflow.integrations.llm import RuleBasedLLMClient

class EnhancedLLMClient(RuleBasedLLMClient):
    \"\"\"增强的 LLM 客户端，结合规则和 AI\"\"\"
    
    def predict_intent(self, text: str, available_tasks: list) -> IntentPrediction:
        # 首先尝试规则匹配
        rule_result = super().predict_intent(text, available_tasks)
        
        if rule_result.confidence > 0.8:
            return rule_result
        
        # 规则匹配置信度低，使用 LLM
        return self._llm_predict(text, available_tasks)
    
    def _llm_predict(self, text: str, tasks: list) -> IntentPrediction:
        # LLM 预测逻辑
        pass
```

## 🔧 MCP 工具集成

### MCP 服务器配置

在 `configs/mcp-config.json` 中配置 MCP 服务器：

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "/allowed/path"]
    },
    "database": {
      "command": "python",
      "args": ["-m", "mcp_server_database", "--connection-string", "sqlite:///data.db"]
    },
    "custom_tools": {
      "command": "./scripts/custom_mcp_server.py",
      "args": ["--config", "custom_config.json"]
    }
  }
}
```

### 内置 MCP 任务

MyWorkflow 现已内置以下通用任务，便于在 CLI 或工作流中直接操作 MCP 工具：

- `mcp.list_servers`：列出已配置的 MCP 服务器，快速确认集成状态
- `mcp.list_tools`：查看指定服务器暴露的工具，支持可选刷新缓存
- `mcp.call_tool`：调用指定服务器的工具，并返回原始结果数据

> 这些任务会自动检测 `TaskContext` 是否已经注入 `MCPToolRunner`，若未配置会给出明确提示。

### 在任务中使用 MCP 工具

```python
@global_task_registry.task(
    name="mcp_enhanced_task",
    description="使用 MCP 工具的任务",
    parameters_model=MCPTaskParameters,
)
def mcp_enhanced_task(context: TaskContext, params: MCPTaskParameters) -> TaskExecutionResult:
    \"\"\"使用 MCP 工具的任务示例\"\"\"
    
    if not context.mcp_client:
        return TaskExecutionResult(
            success=False,
            error="MCP 客户端未配置",
            message="请检查 MCP 配置"
        )
    
    try:
        # 调用 MCP 工具
        result = context.mcp_client.call_tool(
            server_name="filesystem",
            tool_name="read_file",
            arguments={"path": str(params.file_path)}
        )
        
        return TaskExecutionResult(
            success=True,
            data=result,
            message="MCP 工具调用成功"
        )
    
    except Exception as e:
        return TaskExecutionResult(
            success=False,
            error=str(e),
            message="MCP 工具调用失败"
        )
```

## 🚀 工作流初始化功能开发

### 功能概述

工作流初始化功能提供了一套完整的工作流模板管理和快速初始化系统，包括：

- **模板管理**：预定义的工作流模板，支持参数化配置
- **CLI 命令**：命令行工具用于列出模板、查看详情、初始化工作流
- **交互式支持**：在交互式 CLI 中支持工作流初始化命令
- **自定义工作流**：基于任务列表快速创建自定义工作流

### 核心组件

#### 1. 工作流模板系统

模板定义位于 `src/myworkflow/core/workflow_init.py`：

```python
from dataclasses import dataclass
from typing import Dict, List, Any, Optional
from pathlib import Path

@dataclass
class WorkflowTemplate:
    """工作流模板定义"""
    name: str
    version: str
    description: str
    author: str
    tags: List[str]
    steps: List[Dict[str, Any]]
    variables: Dict[str, Any]
    metadata: Dict[str, Any]

# 预定义模板
WORKFLOW_TEMPLATES = {
    "simple_sequence": WorkflowTemplate(
        name="Simple Sequence",
        version="1.0.0",
        description="简单的顺序执行工作流模板",
        author="MyWorkflow Team",
        tags=["basic", "sequence"],
        steps=[
            {
                "name": "start",
                "task": "echo",
                "parameters": {"message": "工作流开始执行"},
                "next": ["end"]
            },
            {
                "name": "end",
                "task": "echo",
                "parameters": {"message": "工作流执行完成"}
            }
        ],
        variables={
            "workflow_name": "simple_workflow",
            "timeout": 300
        },
        metadata={
            "created_at": "2024-01-01",
            "complexity": "low"
        }
    )
}
```

#### 2. CLI 命令实现

CLI 命令集成在 `src/myworkflow/cli/main.py` 中：

```python
import typer
from myworkflow.core.workflow_init import (
    list_templates, list_tasks, get_template_info,
    init_workflow_from_template, init_custom_workflow,
    check_workflow_status
)

app_workflow_init = typer.Typer(help="工作流模板初始化工具")

@app_workflow_init.command("list-templates")
def cmd_list_templates():
    """列出所有可用的工作流模板"""
    templates = list_templates()
    for template in templates:
        typer.echo(f"- {template}")

@app_workflow_init.command("init")
def cmd_init_workflow(
    template: Optional[str] = typer.Option(None, "--template", "-t", help="模板名称"),
    name: str = typer.Option(..., "--name", "-n", help="工作流名称"),
    tasks: Optional[str] = typer.Option(None, "--tasks", help="任务列表（逗号分隔）")
):
    """初始化新的工作流"""
    if template:
        result = init_workflow_from_template(template, name)
    elif tasks:
        task_list = [task.strip() for task in tasks.split(",")]
        result = init_custom_workflow(name, task_list)
    else:
        typer.echo("错误：必须指定 --template 或 --tasks 参数", err=True)
        raise typer.Exit(1)
    
    if result:
        typer.echo(f"✅ 工作流 '{name}' 创建成功：{result}")
    else:
        typer.echo(f"❌ 工作流 '{name}' 创建失败", err=True)
        raise typer.Exit(1)

# 注册到主应用
app.add_typer(app_workflow_init, name="workflow-init")
```

#### 3. 交互式 CLI 集成

新版交互式 shell 通过 `CommandCompleter`（命令/参数上下文补全）与 `KeyBindings`（Tab 接受补全）共同驱动：

- `COMMAND_CATEGORIES` 仅记录顶级命令（不再包含 `<name>` 等占位符），真实参数由补全器动态注入。
- 当用户输入 `/task run`、`/workflow run`、`/workflow-init template-info` 等命令时，补全器会根据 `TaskRegistry`/`WorkflowRegistry`/`list_available_templates()` 自动给出候选列表。
- `prompt_toolkit` 的自定义 Tab 绑定保证 `Tab` ⇒ 接受当前候选；若尚未弹出补全，首次按 `Tab` 会展开列表，后续 ↑↓ 切换候选。
- 需要 `--template=`、`--tasks=` 形式参数时，补全器会处理 `--param=value` 片段并在逗号分隔场景下只替换最后一个 token。

若要扩展新的交互命令：

1. 在 `COMMAND_CATEGORIES` 中增加顶级命令描述（无需写参数占位符）。
2. 在 `CommandCompleter.get_completions` 内为新命令添加分支逻辑，利用注册中心/配置源动态生成候选。
3. 保持补全逻辑“空参数 ⇒ 列出所有候选，输入字符 ⇒ 过滤”这一体验惯例。

### 扩展开发指南

#### 添加新的工作流模板

1. **定义模板结构**：

```python
# 在 WORKFLOW_TEMPLATES 中添加新模板
"my_custom_template": WorkflowTemplate(
    name="My Custom Template",
    version="1.0.0",
    description="自定义工作流模板",
    author="Your Name",
    tags=["custom", "specialized"],
    steps=[
        {
            "name": "setup",
            "task": "ensure_directory",
            "parameters": {"path": "{{output_dir}}"},
            "next": ["process"]
        },
        {
            "name": "process",
            "task": "custom_task",
            "parameters": {"input": "{{input_data}}"},
            "next": ["cleanup"]
        },
        {
            "name": "cleanup",
            "task": "shell",
            "parameters": {"command": "echo 'Processing complete'"}
        }
    ],
    variables={
        "output_dir": "./output",
        "input_data": "default_input"
    },
    metadata={
        "category": "data_processing",
        "estimated_time": "5min"
    }
)
```

2. **支持模板参数化**：

```python
def create_parameterized_template(
    template_name: str,
    custom_params: Dict[str, Any]
) -> WorkflowTemplate:
    """创建参数化模板"""
    base_template = WORKFLOW_TEMPLATES[template_name]
    
    # 替换变量
    updated_steps = []
    for step in base_template.steps:
        updated_step = step.copy()
        for key, value in updated_step["parameters"].items():
            if isinstance(value, str) and value.startswith("{{"):
                param_name = value.strip("{}")
                if param_name in custom_params:
                    updated_step["parameters"][key] = custom_params[param_name]
        updated_steps.append(updated_step)
    
    return WorkflowTemplate(
        name=base_template.name,
        version=base_template.version,
        description=base_template.description,
        author=base_template.author,
        tags=base_template.tags,
        steps=updated_steps,
        variables={**base_template.variables, **custom_params},
        metadata=base_template.metadata
    )
```

#### 添加新的 CLI 命令

1. **扩展命令组**：

```python
@app_workflow_init.command("validate")
def cmd_validate_template(
    template_file: Path = typer.Argument(..., help="模板文件路径")
):
    """验证工作流模板"""
    try:
        # 验证逻辑
        result = validate_workflow_template(template_file)
        if result.is_valid:
            typer.echo("✅ 模板验证通过")
        else:
            typer.echo(f"❌ 模板验证失败：{result.errors}")
            raise typer.Exit(1)
    except Exception as e:
        typer.echo(f"❌ 验证过程出错：{e}", err=True)
        raise typer.Exit(1)
```

2. **更新交互式命令**：

```python
# 在 COMMAND_CATEGORIES 中添加新命令
"Workflow Initialization": {
    # ... 现有命令
    "validate": "验证工作流模板文件",
}

# 在 EXECUTABLE_COMMANDS 中添加
EXECUTABLE_COMMANDS = [
    # ... 现有命令
    "validate",
]
```

### 最佳实践

1. **模板设计原则**：
   - 保持模板简洁和可重用
   - 使用有意义的变量名
   - 提供清晰的描述和标签
   - 考虑错误处理和回滚机制

2. **CLI 命令设计**：
   - 提供清晰的帮助信息
   - 支持常用的选项和参数
   - 实现适当的错误处理
   - 保持命令接口的一致性

3. **扩展性考虑**：
   - 使用插件化架构支持外部模板
   - 支持模板继承和组合
   - 提供模板验证和测试工具
   - 考虑向后兼容性

## 🧪 测试开发

### 单元测试

```python
import pytest
from myworkflow.core.task_spec import TaskContext
from myworkflow.core.registry import global_task_registry

def test_custom_task():
    \"\"\"测试自定义任务\"\"\"
    # 获取任务
    task_spec = global_task_registry.get_task("my_custom_task")
    
    # 创建参数
    params = task_spec.ParametersModel(
        input_text="test",
        repeat_count=3
    )
    
    # 创建上下文
    context = TaskContext()
    
    # 执行任务
    result = task_spec.run(context, params)
    
    # 验证结果
    assert result.success
    assert result.data["result"] == "testtesttest"
    assert result.data["length"] == 12

@pytest.fixture
def mock_context():
    \"\"\"模拟任务上下文\"\"\"
    context = TaskContext()
    context.cache = {}
    return context

def test_workflow_execution(mock_context):
    \"\"\"测试工作流执行\"\"\"
    # 测试工作流逻辑
    pass
```

### 集成测试

```python
import tempfile
from pathlib import Path

def test_file_workflow_integration():
    \"\"\"测试文件操作工作流\"\"\"
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        
        # 执行工作流
        result = run_workflow("file_processing", {
            "input_path": temp_path / "input.txt",
            "output_path": temp_path / "output.txt"
        })
        
        # 验证结果
        assert result.success
        assert (temp_path / "output.txt").exists()
```

## 📦 打包和分发

### 构建分发包

```bash
# 构建 wheel 包
uv build

# 安装到本地测试
pip install dist/myworkflow-*.whl

# 发布到 PyPI（需要配置凭据）
uv publish
```

### Docker 容器化

```dockerfile
FROM python:3.12-slim

WORKDIR /app

# 安装 uv
RUN pip install uv

# 复制项目文件
COPY . .

# 安装依赖
RUN uv sync --frozen

# 设置入口点
ENTRYPOINT ["uv", "run", "myworkflow"]
```

## 🔍 调试和性能优化

### 调试技巧

```python
# 启用详细日志
import logging
logging.basicConfig(level=logging.DEBUG)

# 在任务中添加调试信息
def debug_task(context: TaskContext, params: TaskParameters) -> TaskExecutionResult:
    context.logger.debug(f"任务参数: {params}")
    context.logger.debug(f"上下文缓存: {context.cache}")
    
    # 使用断点调试
    import pdb; pdb.set_trace()
    
    return TaskExecutionResult(success=True)
```

### 工作流调试和故障排除

#### 常见工作流问题

1. **参数名称不匹配**
   ```bash
   # 错误信息：ValidationError: field required
   # 解决方案：检查工作流配置中的参数名称是否与任务模型字段匹配
   uv run myworkflow task list  # 查看任务参数要求
   ```

2. **任务不存在**
   ```bash
   # 错误信息：Task 'task_name' is not registered
   # 解决方案：确认任务名称正确且已注册
   uv run myworkflow task list  # 查看所有可用任务
   ```

3. **工作流文件格式错误**
   ```bash
   # 错误信息：JSON decode error
   # 解决方案：验证 JSON 语法正确性
   python -m json.tool .myworkflow/workflows/workflow_name.json
   ```

4. **路径参数问题**
   ```bash
   # 错误信息：Path does not exist
   # 解决方案：使用相对路径或确保绝对路径存在
   # 推荐使用项目内的相对路径，如 "./README.md"
   ```

#### 调试工作流执行

```python
# 在工作流步骤中添加调试输出
{
  "debug_step": {
    "task": "echo",
    "description": "调试输出当前状态",
    "parameters": {
      "text": "当前步骤: {{previous_step.output}}"
    }
  }
}
```

### 性能监控

```python
import time
from functools import wraps

def monitor_performance(func):
    \"\"\"性能监控装饰器\"\"\"
    @wraps(func)
    def wrapper(context: TaskContext, params):
        start_time = time.time()
        result = func(context, params)
        execution_time = time.time() - start_time
        
        context.logger.info(f"任务 {func.__name__} 执行时间: {execution_time:.2f}s")
        return result
    
    return wrapper

@monitor_performance
@global_task_registry.task(...)
def monitored_task(context, params):
    # 任务逻辑
    pass
```

## 📚 扩展阅读

- [架构设计](architecture.md) - 深入了解系统架构
- [核心概念](concepts.md) - 任务和工作流的详细概念
- [用户指南](user-guide.md) - 最终用户使用指南
- [Typer 文档](https://typer.tiangolo.com/) - CLI 框架文档
- [Pydantic 文档](https://docs.pydantic.dev/) - 数据验证框架
- [LangGraph 文档](https://langchain-ai.github.io/langgraph/) - 工作流引擎

---

**Happy Coding!** 🚀 如有问题，请查看文档或创建 GitHub Issue。
