# MyWorkflow CLI 文档

MyWorkflow CLI 是一个基于 Python 的现代工作流编排工具，集成 LLM 意图解析、LangGraph 工作流引擎、MCP 工具协议和事件驱动触发器。

## 📚 文档目录

### 核心概念
- [架构设计](architecture.md) - 项目整体架构和模块设计
- [任务与工作流](concepts.md) - 核心概念详解和开发指南

### 快速开始
- [安装指南](#安装) - 环境配置和安装步骤
- [基本用法](#基本用法) - CLI 命令和交互式使用
- [配置说明](#配置) - 环境变量和配置文件

### 开发指南
- [任务开发](concepts.md#自定义任务开发) - 创建自定义任务
- [工作流构建](concepts.md#工作流设计模式) - 设计工作流模式
- [最佳实践](concepts.md#最佳实践) - 开发和设计建议

## 🚀 安装

### 系统要求
- Python 3.12+
- uv 包管理器

### 安装步骤
```bash
# 克隆项目
git clone https://github.com/your-org/myworkflow.git
cd myworkflow

# 安装依赖
uv sync

# 创建配置文件
cp .env.example .env

# 验证安装
uv run myworkflow --help
```

### 全局安装
```bash
# 使用 pipx 全局安装
pipx install --include-deps .

# 使用简写命令
mw --help
```

## 🎯 基本用法

### CLI 命令
```bash
# 查看帮助
myworkflow --help

# 列出所有任务
myworkflow task list

# 执行单个任务
myworkflow task run echo --text "Hello World"

# 执行工作流
myworkflow workflow run git_commit_workflow

# 交互式模式
myworkflow interactive
```

### 交互式 Shell
```bash
# 启动交互式 shell
myworkflow interactive

# 在交互式 shell 中:
> execute echo --text "Hello"  # 执行命令
> /task list                  # 使用斜杠命令
> 自然语言描述                # LLM 意图解析
```

## ⚙️ 配置

### 环境变量 (.env)
```env
# LLM 配置（可选）
MYWORKFLOW_LLM_API_KEY=sk-...                    # LLM API 密钥
MYWORKFLOW_LLM_MODEL=deepseek-chat               # 模型名称
MYWORKFLOW_LLM_BASE_URL=https://api.deepseek.com/v1  # API 地址

# MCP 配置
MYWORKFLOW_MCP_CONFIG=./configs/mcp-config.json  # MCP 配置文件
MYWORKFLOW_CONFIG_FILE=./configs/app_config.json # 应用配置文件
```

### 配置文件
- `configs/app_config.json` - 应用默认设置
- `configs/mcp-config.json` - MCP 服务器配置
- `configs/workflow.json` - 工作流参数定义

## 🏗️ 架构概览

```
┌─────────────────────────────────────────────────────────────┐
│                    CLI Interface Layer                      │
│  ┌─────────────┐ ┌──────────────┐ ┌───────────────────┐   │
│  │   main.py   │ │ interactive.py│ │     entry.py      │   │
│  └─────────────┘ └──────────────┘ └───────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                   Core Domain Layer                         │
│  ┌─────────────┐ ┌──────────────┐ ┌───────────────────┐   │
│  │ task_spec.py│ │ registry.py  │ │   workflow.py     │   │
│  └─────────────┘ └──────────────┘ └───────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│              Integration & Infrastructure Layer             │
│  ┌─────────────┐ ┌──────────────┐ ┌───────────────────┐   │
│  │   llm.py    │ │    mcp.py    │ │   config.py       │   │
│  └─────────────┘ └──────────────┘ └───────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

## 🔧 核心概念

### 任务 (Task)
任务是**最小执行单元**，具有原子性、自包含、可复用的特征。

**特点**：
- 单一职责，不可再分
- 独立的参数模型和执行逻辑
- 可在不同工作流中重复使用
- 无状态执行

[详细了解任务概念 →](concepts.md#任务-task)

### 工作流 (Workflow)
工作流是**任务的有序编排**，通过 DAG 结构定义任务间的执行顺序和依赖关系。

**特点**：
- 有向无环图 (DAG) 结构
- 任务间状态传递
- 条件执行和分支逻辑
- 完整的生命周期管理

[详细了解工作流概念 →](concepts.md#工作流-workflow)

## 📋 内置任务

### 通用任务
- `echo` - 回显消息
- `shell` - 执行 shell 命令

### 文件操作
- `write_file` - 写入文件
- `read_file` - 读取文件
- `list_directory` - 列出目录内容

### Git 操作
- `git_command` - 执行 Git 命令
- `git_status` - 获取 Git 状态

## 🎨 工作流示例

### 简单顺序工作流
```json
{
  "name": "simple_sequence",
  "entry_step": "write_file",
  "steps": {
    "write_file": {
      "task_name": "write_file",
      "next_steps": ["read_file"]
    },
    "read_file": {
      "task_name": "read_file",
      "next_steps": []
    }
  }
}
```

### Git 自动化工作流
```json
{
  "name": "git_workflow",
  "entry_step": "check_status",
  "steps": {
    "check_status": {
      "task_name": "git_status",
      "next_steps": ["commit_changes"]
    },
    "commit_changes": {
      "task_name": "git_command",
      "parameters": {
        "command": ["commit", "-m", "Automated commit"]
      },
      "next_steps": []
    }
  }
}
```

[查看更多工作流设计模式 →](concepts.md#工作流设计模式)

## 🚀 快速开发

### 创建自定义任务
```python
from myworkflow.core.task_spec import TaskParameters, TaskExecutionResult
from myworkflow.core.registry import global_task_registry

class MyTaskParameters(TaskParameters):
    input_value: str
    multiplier: int = 2

@global_task_registry.task(
    name="my_custom_task",
    description="自定义任务示例",
    parameters_model=MyTaskParameters,
)
def my_custom_task(context, params):
    result = params.input_value * params.multiplier
    return TaskExecutionResult(
        success=True,
        data={"result": result}
    )
```

### 构建工作流
```python
from myworkflow.core.workflow import WorkflowBuilder

def build_my_workflow():
    builder = WorkflowBuilder("my_workflow")

    # 添加步骤
    builder.add_step("task_a", "step_a")
    builder.add_step("task_b", "step_b", next_steps=[])

    # 连接步骤
    builder.connect("step_a", "step_b")

    return builder.build()
```

## 🔗 相关链接

- [架构设计详解](architecture.md) - 深入了解项目架构
- [概念与开发指南](concepts.md) - 任务与工作流开发
- [GitHub 仓库](https://github.com/your-org/myworkflow) - 源码和贡献
- [问题反馈](https://github.com/your-org/myworkflow/issues) - 报告问题或建议

## 📞 支持

如有问题或建议，请通过以下方式联系：
- 创建 GitHub Issue
- 查看文档中的详细指南
- 参考示例代码和最佳实践

---

**MyWorkflow CLI** - 让工作流编排变得简单而强大！ 🚀

[开始使用 → 安装指南](#安装) | [深入了解 → 架构设计](architecture.md) | [开发任务 → 概念指南](concepts.md)