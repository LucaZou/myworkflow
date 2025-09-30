# 任务(Task)与工作流(Workflow)概念详解

## 基本概念

### 任务 (Task)

**定义**：任务是 MyWorkflow CLI 中的**最小执行单元**，具有原子性、自包含、可复用的特征。

**核心特征**：
- **原子性**：单一职责，不可再分
- **自包含**：独立的参数模型和执行逻辑
- **可复用**：可在不同工作流中重复使用
- **无状态**：执行不依赖其他任务状态
- **类型安全**：使用泛型和 Pydantic 确保参数验证

**任务结构**：
```python
# 1. 定义参数模型
class EchoParameters(TaskParameters):
    text: str
    count: int = 1

# 2. 实现任务函数
@global_task_registry.task(
    name="echo",
    description="Echo a message back to the console",
    parameters_model=EchoParameters,
)
def echo_task(context: TaskContext, params: EchoParameters) -> TaskExecutionResult:
    # 任务逻辑
    for i in range(params.count):
        context.logger.info(f"Echo: {params.text}")

    # 返回结果
    return TaskExecutionResult(
        success=True,
        message=f"Echoed '{params.text}' {params.count} times",
        data={"echoed_text": params.text, "count": params.count}
    )
```

### 工作流 (Workflow)

**定义**：工作流是**任务的有序编排**，通过 DAG (有向无环图) 结构定义任务间的执行顺序和依赖关系。

**核心特征**：
- **编排性**：DAG 结构定义执行顺序
- **状态传递**：任务间通过 `context.cache` 共享数据
- **条件执行**：基于前序任务结果的分支逻辑
- **生命周期管理**：启动、执行、终止的完整管理
- **错误处理**：支持失败重试和回滚机制

## 任务 vs 工作流对比

| 维度 | 任务 (Task) | 工作流 (Workflow) |
|------|-------------|-------------------|
| **粒度** | 原子操作 | 宏观流程 |
| **复杂度** | 简单明确 | 复杂协调 |
| **依赖关系** | 无外部依赖 | 任务间依赖 |
| **状态管理** | 无状态 | 有状态传递 |
| **复用性** | 高度复用 | 场景特定 |
| **执行方式** | 独立执行 | 按图编排 |
| **错误处理** | 单个任务级别 | 整个流程级别 |
| **数据传递** | 参数输入 | 上下文缓存 |

## 任务类型

### 1. 内置任务类型

**通用任务** (`core/tasks/common.py`)：
- `echo`: 回显消息到控制台
- `shell`: 执行 Shell 命令并捕获输出

**文件操作** (`core/tasks/file_ops.py`)：
- `write_file`: 写入文本内容到文件
- `read_file`: 读取文件内容
- `list_directory`: 列出目录内容
- `copy_file`: 复制文件
- `move_file`: 移动或重命名文件
- `delete_file`: 删除文件

**Git 操作** (`core/tasks/git_ops.py`)：
- `git_command`: 执行 Git 命令并捕获输出
- `git_status`: 获取 Git 仓库状态

**网络操作** (`core/tasks/network_ops.py`)：
- `http_request`: 发送 HTTP 请求
- `download_file`: 从 URL 下载文件
- `check_url`: 检查 URL 可访问性

**数据处理** (`core/tasks/data_ops.py`)：
- `json_process`: JSON 数据处理（提取、过滤、转换）
- `csv_process`: CSV 数据处理
- `text_process`: 文本处理（正则匹配、替换、格式化）

**系统操作** (`core/tasks/system_ops.py`)：
- `env_var`: 环境变量管理
- `process_mgmt`: 进程管理
- `system_info`: 系统信息获取
- `service_mgmt`: 服务管理
- `desktop_notification`: 桌面通知（支持 WSL）

### 2. 自定义任务开发

**开发步骤**：
1. 定义参数模型继承 `TaskParameters`
2. 创建任务函数，签名：`(TaskContext, params) -> TaskExecutionResult`
3. 使用 `@global_task_registry.task()` 装饰器注册
4. 在模块 `__init__.py` 中导入以确保注册

**示例：自定义 HTTP 请求任务**
```python
from pydantic import BaseModel, Field
from myworkflow.core.task_spec import TaskParameters, TaskExecutionResult, TaskContext
from myworkflow.core.registry import global_task_registry

class HttpRequestParameters(TaskParameters):
    url: str = Field(description="请求 URL")
    method: str = Field(default="GET", description="HTTP 方法")
    headers: dict = Field(default_factory=dict, description="请求头")
    timeout: int = Field(default=30, description="超时时间")

@global_task_registry.task(
    name="http_request",
    description="执行 HTTP 请求",
    parameters_model=HttpRequestParameters,
)
def http_request_task(context: TaskContext, params: HttpRequestParameters) -> TaskExecutionResult:
    import httpx

    try:
        response = httpx.request(
            method=params.method,
            url=params.url,
            headers=params.headers,
            timeout=params.timeout
        )

        return TaskExecutionResult(
            success=response.status_code < 400,
            message=f"HTTP {params.method} {params.url} - {response.status_code}",
            data={
                "status_code": response.status_code,
                "headers": dict(response.headers),
                "text": response.text
            }
        )
    except Exception as e:
        return TaskExecutionResult(
            success=False,
            message=f"HTTP 请求失败: {str(e)}",
            error=e
        )
```

## 工作流设计模式

### 1. 顺序执行模式

最简单的线性执行流程：
```python
from myworkflow.core.workflow import WorkflowBuilder

def build_sequential_workflow():
    builder = WorkflowBuilder("sequential_demo")

    # 步骤1: 创建文件
    builder.add_step("write_file", "step1")

    # 步骤2: 读取文件
    builder.add_step("read_file", "step2", next_steps=[])

    # 连接步骤1到步骤2
    builder.connect("step1", "step2")

    return builder.build()
```

### 2. 并行执行模式

多个任务并行执行：
```python
def build_parallel_workflow():
    builder = WorkflowBuilder("parallel_demo")

    # 并行任务
    builder.add_step("task_a", "step_a")
    builder.add_step("task_b", "step_b")
    builder.add_step("task_c", "step_c")

    # 聚合步骤
    builder.add_step("aggregate", "final_step", next_steps=[])

    # 并行连接到聚合
    builder.connect("step_a", "final_step")
    builder.connect("step_b", "final_step")
    builder.connect("step_c", "final_step")

    return builder.build()
```

### 3. 条件分支模式

基于条件选择执行路径：
```python
def build_conditional_workflow():
    builder = WorkflowBuilder("conditional_demo")

    # 检查步骤
    builder.add_step("check_condition", "check")

    # 分支路径
    builder.add_step("path_a", "path_a")
    builder.add_step("path_b", "path_b")

    # 汇聚点
    builder.add_step("merge", "merge", next_steps=[])

    # 条件连接
    builder.connect("check", "path_a")  # 条件A
    builder.connect("check", "path_b")  # 条件B
    builder.connect("path_a", "merge")
    builder.connect("path_b", "merge")

    return builder.build()
```

### 4. 循环模式

通过状态管理实现循环：
```python
def build_loop_workflow():
    builder = WorkflowBuilder("loop_demo")

    # 初始化计数器
    builder.add_step("init_counter", "init")

    # 循环条件检查
    builder.add_step("check_loop", "check")

    # 循环体
    builder.add_step("loop_body", "body")

    # 计数器递增
    builder.add_step("increment_counter", "increment")

    # 循环连接
    builder.connect("init", "check")
    builder.connect("check", "body")     # 条件满足
    builder.connect("body", "increment")
    builder.connect("increment", "check") # 循环回到检查

    return builder.build()
```

## 数据传递机制

### 1. 上下文缓存 (`context.cache`)

任务间通过缓存共享数据：
```python
# 任务A: 生成数据
def task_a(context: TaskContext, params) -> TaskExecutionResult:
    data = {"value": 42, "message": "Hello World"}

    # 存储到缓存
    context.cache["task_a_result"] = data

    return TaskExecutionResult(success=True, data=data)

# 任务B: 使用数据
def task_b(context: TaskContext, params) -> TaskExecutionResult:
    # 从缓存获取前序结果
    if "task_a_result" in context.cache:
        previous_data = context.cache["task_a_result"]
        value = previous_data["value"]

        # 基于前序数据计算
        result = value * 2

        return TaskExecutionResult(
            success=True,
            data={"doubled_value": result}
        )

    return TaskExecutionResult(
        success=False,
        message="未找到前序任务数据"
    )
```

### 2. 参数引用机制

通过参数配置引用其他任务的输出：
```python
def build_data_flow_workflow():
    builder = WorkflowBuilder("data_flow_demo")

    # 数据源任务
    builder.add_step("generate_data", "data_source")

    # 数据处理任务，引用数据源
    builder.add_step(
        "process_data",
        "processor",
        parameters={
            "input_key": "data_source",  # 引用任务名
            "input_field": "raw_data"   # 引用字段
        }
    )

    builder.connect("data_source", "processor")

    return builder.build()
```

## 错误处理机制

### 1. 任务级别错误处理

每个任务独立处理错误：
```python
@global_task_registry.task(name="risky_task", ...)
def risky_task(context: TaskContext, params) -> TaskExecutionResult:
    try:
        # 可能失败的操作
        result = perform_risky_operation()

        return TaskExecutionResult(
            success=True,
            data={"result": result}
        )

    except SpecificException as e:
        # 特定异常处理
        context.logger.error(f"特定错误: {e}")
        return TaskExecutionResult(
            success=False,
            message=f"特定错误: {str(e)}",
            error=e
        )

    except Exception as e:
        # 通用异常处理
        context.logger.exception("未预期的错误")
        return TaskExecutionResult(
            success=False,
            message=f"未预期的错误: {str(e)}",
            error=e
        )
```

### 2. 工作流级别错误处理

工作流引擎处理任务失败：
```python
# 工作流定义包含错误处理策略
def build_error_handling_workflow():
    builder = WorkflowBuilder("error_handling_demo")

    # 主任务
    builder.add_step("main_task", "main")

    # 错误处理任务
    builder.add_step("error_handler", "error_handler")

    # 恢复任务
    builder.add_step("recovery", "recovery", next_steps=[])

    # 正常流程
    builder.connect("main", "recovery")

    # 错误处理流程
    builder.connect("main", "error_handler")  # 失败时
    builder.connect("error_handler", "recovery")

    return builder.build()
```

## 最佳实践

### 1. 任务设计原则

**单一职责**：
```python
# ✅ 好：单一职责
def read_file_task(context, params):
    # 只负责读取文件
    content = read_file(params.file_path)
    return TaskExecutionResult(success=True, data={"content": content})

# ❌ 不好：多重职责
def file_operation_task(context, params):
    # 读取、处理、保存都在一个任务中
    content = read_file(params.file_path)
    processed = process_content(content)
    save_file(params.output_path, processed)
    # ... 太复杂
```

**参数清晰**：
```python
# ✅ 好：参数明确
class FileOperationParameters(TaskParameters):
    file_path: str = Field(description="要处理的文件路径")
    encoding: str = Field(default="utf-8", description="文件编码")

# ❌ 不好：参数模糊
class VagueParameters(TaskParameters):
    input: str  # 不清楚是什么
    options: dict = {}  # 太通用
```

### 2. 工作流设计原则

**明确依赖**：
```python
# ✅ 好：依赖关系清晰
builder.add_step("download", "download")
builder.add_step("process", "process")
builder.connect("download", "process")  # 明确依赖

# ❌ 不好：隐式依赖
builder.add_step("download", "download")
builder.add_step("process", "process")  # 假设 download 已完成
```

**错误处理**：
```python
# ✅ 好：包含错误处理
builder.add_step("main_task", "main")
builder.add_step("error_handler", "error")
builder.connect("main", "error")  # 错误路径

# ❌ 不好：无错误处理
builder.add_step("risky_task", "risky")  # 失败时整个工作流失败
```

### 3. 数据传递最佳实践

**最小化数据**：
```python
# ✅ 好：只传递需要的数据
context.cache["user_data"] = {"id": user.id, "name": user.name}

# ❌ 不好：传递整个对象
context.cache["user"] = user  # 可能包含敏感信息
```

**明确契约**：
```python
# ✅ 好：明确数据契约
class TaskAResult(TypedDict):
    user_id: int
    user_name: str

# ❌ 不好：模糊的数据结构
result = {"data": some_data, "more": other_data}  # 结构不清晰
```

## 工作流配置格式

### 新格式配置文件

MyWorkflow 引入了新的工作流配置格式，支持丰富的元数据和步骤定义。配置文件采用 JSON 格式，包含以下主要部分：

#### 配置文件结构

```json
{
  "name": "workflow_name",
  "version": "1.0.0",
  "description": "工作流描述",
  "author": "作者信息",
  "tags": ["标签1", "标签2"],
  "entry_step": "入口步骤名称",
  "steps": {
    "步骤名称": {
      "task": "任务名称",
      "description": "步骤描述",
      "next": "下一步骤",
      "parameters": {},
      "condition": "执行条件",
      "timeout": 60,
      "retry_count": 3
    }
  },
  "timeout": 300,
  "environment": {},
  "variables": {},
  "metadata": {}
}
```

#### 字段详细说明

**元数据字段**：
- `name`: 工作流唯一标识符，用于命令行调用
- `version`: 版本号，遵循语义化版本规范
- `description`: 工作流功能描述
- `author`: 作者信息
- `tags`: 标签数组，用于分类和搜索

**执行控制**：
- `entry_step`: 工作流入口步骤名称
- `timeout`: 全局超时时间（秒）
- `environment`: 环境变量设置
- `variables`: 自定义变量定义
- `metadata`: 额外元数据信息

**步骤定义**：
- `task`: 要执行的任务名称（必须是已注册的任务）
- `description`: 步骤功能描述
- `next`: 下一个步骤名称（可选，支持字符串或数组）
- `parameters`: 任务参数对象
- `condition`: 执行条件表达式（可选）
- `timeout`: 步骤级超时时间（可选）
- `retry_count`: 失败重试次数（可选）

#### 变量引用机制

在参数中可以引用其他步骤的输出结果：

```json
{
  "steps": {
    "git_command": {
      "task": "git_command",
      "parameters": {
        "command": "log",
        "args": ["--oneline", "-10"]
      }
    },
    "write_file": {
      "task": "write_file",
      "parameters": {
        "file_path": "/tmp/git-log.txt",
        "content": "{{git_command.output}}",
        "mode": "w"
      }
    },
    "notification": {
      "task": "desktop_notification",
      "parameters": {
        "title": "Git Log 完成",
        "message": "处理了 {{git_command.output}} 的内容"
      }
    }
  }
}
```

**引用语法**：
- `{{step_name.output}}`: 引用指定步骤的输出
- `{{step_name.data.field}}`: 引用步骤输出数据的特定字段
- `{{variables.var_name}}`: 引用自定义变量

#### 配置文件示例

**简单顺序工作流**：
```json
{
  "name": "simple_sequence",
  "version": "1.0.0",
  "description": "简单的顺序执行工作流",
  "entry_step": "step1",
  "steps": {
    "step1": {
      "task": "echo",
      "description": "输出开始消息",
      "next": "step2",
      "parameters": {
        "text": "工作流开始"
      }
    },
    "step2": {
      "task": "shell",
      "description": "执行系统命令",
      "parameters": {
        "command": ["date"]
      }
    }
  }
}
```

**条件分支工作流**：
```json
{
  "name": "conditional_workflow",
  "version": "1.0.0",
  "description": "基于条件的分支工作流",
  "entry_step": "check_condition",
  "steps": {
    "check_condition": {
      "task": "shell",
      "description": "检查条件",
      "next": ["path_a", "path_b"],
      "parameters": {
        "command": ["test", "-f", "/tmp/flag.txt"]
      }
    },
    "path_a": {
      "task": "echo",
      "description": "条件为真时执行",
      "condition": "{{check_condition.success}}",
      "parameters": {
        "text": "文件存在"
      }
    },
    "path_b": {
      "task": "echo",
      "description": "条件为假时执行",
      "condition": "not {{check_condition.success}}",
      "parameters": {
        "text": "文件不存在"
      }
    }
  }
}
```

### 传统格式兼容性

系统仍然支持传统的参数文件格式，用于向后兼容：

```json
{
  "task1": {
    "parameter1": "value1",
    "parameter2": "value2"
  },
  "task2": {
    "parameter1": "value1"
  }
}
```

### 配置文件管理

**文件位置**：
- 新格式配置文件放置在 `.myworkflow/workflows/` 目录下
- 文件名即为工作流名称（不含扩展名）
- 支持 `.json` 扩展名

**动态加载**：
- 系统启动时自动扫描 `.myworkflow/workflows/` 目录
- 支持热加载，无需重启即可识别新配置
- 通过 `WorkflowRegistry` 管理所有工作流配置

**命令行操作**：
```bash
# 列出所有工作流
myworkflow workflow list

# 查看工作流详情
myworkflow workflow info <workflow_name>

# 执行工作流
myworkflow workflow run-by-name <workflow_name>
```

## 总结

任务和工作流是 MyWorkflow CLI 的两个核心概念：

- **任务**是原子性的执行单元，注重**单一职责**和**可复用性**
- **工作流**是任务的编排组合，注重**流程控制**和**状态管理**
- 通过**上下文缓存**实现任务间的数据传递
- 支持**多种设计模式**（顺序、并行、条件、循环）
- 提供**完善的错误处理**机制

理解这些概念和模式，可以帮助你设计出高效、可靠的工作流系统。建议从简单的顺序工作流开始，逐步掌握更复杂的编排模式。