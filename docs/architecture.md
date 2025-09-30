# MyWorkflow CLI 架构设计

## 项目概述

MyWorkflow CLI 是一个基于 Python 3.12+ 的现代工作流编排工具，采用分层架构设计，集成 Typer CLI 框架、LangGraph 工作流引擎、LLM 意图解析和 MCP 工具协议。

## 架构分层

```mermaid
graph TD
    CLI[CLI Layer] --> BOOT[Bootstrap Layer]
    BOOT --> CORE[Core Domain Layer]
    BOOT --> INT[Integration Layer]

    CORE --> TS[Task Specification]
    CORE --> REG[Task Registry]
    CORE --> WF[Workflow Engine]
    CORE --> EVENT[Event System]

    INT --> LLM[LLM Integration]
    INT --> MCP[MCP Protocol]
    INT --> CONFIG[Configuration]

    TS --> REG
    WF --> REG
    EVENT --> REG
```

## 核心模块

### 1. CLI 接口层 (`src/myworkflow/cli/`)

**模块职责**：用户交互接口，命令解析和结果展示

**核心组件**：
- `main.py`: Typer 应用主入口，定义命令结构
- `interactive.py`: 交互式 shell，支持自然语言输入
- `entry.py`: 全局快捷命令入口 (`mw`)

**命令结构**：
```bash
myworkflow task list          # 任务管理
myworkflow task run echo      # 执行任务
myworkflow workflow run       # 工作流执行
myworkflow events watch       # 事件监听
myworkflow interactive        # 交互模式
```

### 2. 引导层 (`src/myworkflow/bootstrap.py`)

**模块职责**：应用初始化，依赖注入，组件生命周期管理

**核心功能**：
- 配置加载和验证
- 任务注册表初始化
- 集成组件实例化（LLM、MCP）
- 日志系统配置

### 3. 核心域层 (`src/myworkflow/core/`)

#### 3.1 配置管理 (`config/`)

**模块结构**：
- `settings.py`: 应用配置类和环境变量加载
- `paths.py`: 配置路径管理和查找逻辑
- `initialization.py`: 配置文件初始化功能

**核心功能**：
- 统一的配置路径管理
- 环境变量加载和验证
- 配置文件自动初始化

#### 3.2 工作流管理 (`workflow/`)

**模块结构**：
- `definition.py`: 工作流核心定义和编排器
- `config.py`: 工作流配置模型和注册表
- `initialization.py`: 工作流模板和初始化功能

**核心功能**：
- 基于 LangGraph 的 DAG 实现
- 工作流模板管理
- 配置驱动的工作流创建

#### 3.3 任务规范 (`task_spec.py`)

**核心抽象**：
```python
class TaskSpec(Generic[ParametersT]):
    ParametersModel: Type[ParametersT]
    def run(self, context: TaskContext, params: ParametersT) -> TaskExecutionResult
```

**设计特点**：
- 泛型类型安全：编译时参数验证
- Pydantic 模型：运行时数据验证
- 上下文注入：统一的运行时环境

#### 3.4 任务注册表 (`registry.py`)

**功能特性**：
- 单例模式：`global_task_registry`
- 装饰器注册：`@registry.task()`
- 运行时解析：按名称查找任务
- 生命周期管理：注册、发现、执行

#### 3.5 内置任务 (`tasks/`)

**基础任务模块**：
- `common.py`: 通用任务（echo、shell）
- `file_ops.py`: 文件操作任务
- `git_ops.py`: Git 操作任务
- `network_ops.py`: 网络操作任务
- `data_ops.py`: 数据处理任务
- `system_ops.py`: 系统操作任务

#### 3.6 专业化任务 (`specialized_tasks/`)

**高级任务模块**：
- `git_analysis.py`: Git 分析任务（git_log_analysis、multi_branch_git_log）

#### 3.7 工作流构建器 (Workflow Builders)

位于 `src/myworkflow/core/builders/` 目录，提供预定义的工作流构建函数：

- **通用构建器** (`__init__.py`): 导出所有构建器函数
- **Git 构建器** (`git.py`): 提供 Git 相关的工作流构建功能

**工作流构建函数**：
- `git.py`: Git 相关工作流构建器（build_git_log_workflow、build_git_analysis_workflow）

#### 3.7 事件系统 (`events/listener.py`)

**文件系统事件监听**：
- 基于 Watchdog 库
- 支持递归目录监听
- 可配置的事件过滤器
- 与工作流集成的触发机制

### 4. 集成层 (`src/myworkflow/integrations/`)

#### 4.1 LLM 集成 (`llm.py`)

**意图解析服务**：
```python
class BaseLLMClient(ABC):
    def predict_intent(self, text: str, tasks: Iterable[TaskSpec]) -> IntentPrediction
```

**实现策略**：
- 规则引擎：无 API key 时的回退方案
- OpenAI 兼容：支持多种 LLM 服务
- 本地缓存：减少 API 调用开销

#### 4.2 MCP 协议 (`mcp.py`)

**模型上下文协议集成**：
- 服务器发现和连接
- 工具调用和结果处理
- 配置驱动的服务器管理

## 任务系统设计

### 任务生命周期

```mermaid
sequenceDiagram
    participant CLI
    participant Registry
    participant Task
    participant Context

    CLI->>Registry: 查找任务
    Registry->>CLI: 返回 TaskSpec
    CLI->>Task: 创建参数模型
    Task->>Task: 验证参数
    Task->>Context: 创建执行上下文
    Task->>Task: 执行 run()
    Task->>CLI: 返回执行结果
```

### 内置任务类型

**通用任务** (`core/tasks/common.py`)：
- `echo`: 消息回显
- `shell`: Shell 命令执行

**文件操作** (`core/tasks/file_ops.py`)：
- `write_file`: 文件写入
- `read_file`: 文件读取
- `list_directory`: 目录列表

**Git 集成** (`core/tasks/git_ops.py`)：
- `git_command`: Git 命令执行
- `git_status`: 状态检查

## 工作流执行模型

### DAG 构建过程

```python
# 工作流定义示例
def build_git_workflow():
    builder = WorkflowBuilder("git_workflow")

    # 添加步骤
    builder.add_step("git_status", "check_status")
    builder.add_step("git_command", "commit_changes")

    # 连接依赖
    builder.connect("check_status", "commit_changes")

    return builder.build()
```

### 执行流程

1. **编译阶段**：验证 DAG 无环，检查任务存在性
2. **调度阶段**：按拓扑序排列任务执行顺序
3. **执行阶段**：逐个执行任务，传递上下文状态
4. **错误处理**：失败时执行回滚或错误处理任务

## 配置管理

### 环境变量配置

```bash
MYWORKFLOW_LLM_API_KEY=sk-...                    # LLM API 密钥
MYWORKFLOW_LLM_MODEL=deepseek-chat               # 模型选择
MYWORKFLOW_LLM_BASE_URL=https://api.deepseek.com/v1  # API 地址
MYWORKFLOW_MCP_CONFIG=./configs/mcp-config.json  # MCP 配置
MYWORKFLOW_CONFIG_FILE=./configs/app_config.json # 应用配置
```

### 配置文件结构

**应用配置** (`configs/app_config.json`)：
```json
{
  "workflows": {
    "default_timeout": 300,
    "max_parallel_tasks": 5
  },
  "llm": {
    "fallback_to_rules": true,
    "cache_predictions": true
  }
}
```

## 扩展性设计

### 水平扩展

**新任务类型**：
1. 定义参数模型继承 `TaskParameters`
2. 实现任务函数，使用 `@registry.task()` 注册
3. 在模块 `__init__.py` 中导入确保注册

**新工作流**：
1. 创建构建函数返回 `WorkflowDefinition`
2. 在 CLI 模块注册命令
3. 添加到配置文件

### 垂直扩展

**参数模型扩展**：
- Pydantic 模型支持嵌套结构
- 动态参数验证规则
- 自定义序列化器

**上下文增强**：
- 扩展 `TaskContext` 属性
- 集成外部服务客户端
- 添加监控和指标收集

## 技术栈

### 核心依赖

- **Typer 0.12+**: CLI 框架，类型安全
- **Pydantic 2.6+**: 数据验证和序列化
- **LangGraph 0.0.52+**: 工作流编排引擎
- **httpx 0.27+**: HTTP 客户端
- **watchdog 4.0+**: 文件系统事件监听
- **loguru 0.7+**: 日志系统
- **rich 13.7+**: 终端富文本输出

### 开发工具

- **uv**: 现代 Python 包管理器
- **mypy**: 静态类型检查
- **ruff**: 代码格式化和检查

## 质量保证

### 类型安全
- 全面使用类型注解
- 泛型约束确保编译时检查
- Pydantic 模型运行时验证

### 错误处理
- 分层异常处理策略
- 优雅降级机制
- 详细的错误信息和日志

### 测试策略
- 单元测试覆盖核心逻辑
- 集成测试验证工作流
- 端到端测试 CLI 功能

## 部署和运维

### 安装方式
- **开发模式**: `uv sync` + `uv run`
- **全局安装**: `pipx install --include-deps .`
- **容器化**: Docker 多阶段构建

### 监控指标
- 任务执行时间和成功率
- 工作流完成状态统计
- 系统资源使用情况
- LLM API 调用性能

## 路线图

### 近期计划
- [ ] 完善测试覆盖率
- [ ] 添加性能监控
- [ ] 增强错误恢复机制

### 长期规划
- [ ] Web UI 管理界面
- [ ] 分布式执行支持
- [ ] 插件生态系统
- [ ] 企业级权限管理