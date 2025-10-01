# 用户指南

本指南面向最终使用者，说明如何配置环境、运行 CLI、利用工作流与通用任务。

## 🚀 快速开始

### 系统要求
- Python 3.12+
- uv 包管理器

### 安装步骤

1. 克隆项目并安装依赖：
   ```bash
   git clone https://github.com/your-org/myworkflow.git
   cd myworkflow
   uv sync
   ```

2. 创建配置文件：
   ```bash
   cp .env.example .env
   ```

3. 验证安装：
   ```bash
   uv run myworkflow --help
   ```

### 全局安装（推荐）

使用 pipx 进行全局安装：
```bash
pipx install --include-deps .
```

安装后可使用简写命令：
```bash
mw --help           # 查看帮助
mw                  # 进入交互式模式
mw task list        # 列出所有任务
```

## ⚙️ 配置说明

### 配置文件初始化

使用内置的配置管理命令快速初始化配置文件：

```bash
# 初始化所有配置文件
myworkflow config init

# 检查配置文件状态
myworkflow config status

# 仅创建缺失的配置文件
myworkflow config auto-init

# 强制覆盖已存在的配置文件
myworkflow config init --force
```

### 环境变量配置 (.env)

根据需求填写 `.env` 文件：

```env
# LLM 配置（可选）
MYWORKFLOW_LLM_API_KEY=sk-...                    # LLM API 密钥
MYWORKFLOW_LLM_MODEL=deepseek-chat               # 模型名称
MYWORKFLOW_LLM_BASE_URL=https://api.deepseek.com/v1  # API 地址

# MCP 配置（可选）
MYWORKFLOW_MCP_CONFIG=./.myworkflow/mcp_config.json  # MCP 配置文件

# 应用配置（可选）
MYWORKFLOW_CONFIG_FILE=./.myworkflow/app_config.json # 应用配置文件
```

**注意**：
- 若未提供 LLM API Key，系统会自动回退到规则匹配解析
- 若未配置 MCP，相关功能将被禁用
- 缺省情况下系统仍可正常运行
- 配置文件现在统一管理在 `.myworkflow/` 目录下

### 配置文件

#### .myworkflow 目录结构

MyWorkflow 使用 `.myworkflow/` 目录统一管理所有配置文件：

```
.myworkflow/
├── app_config.json      # 应用配置
├── mcp_config.json      # MCP 配置
└── workflows/           # 工作流定义目录
    ├── git-log-notify.json
    ├── multi-branch-git-log.json
    └── custom_workflow.json
```

#### MCP 配置 (.myworkflow/mcp_config.json)

MCP 配置文件格式符合 [`mcp-use`](https://github.com/mcp-use/mcp-use) 最新文档：

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "/path/to/allowed/files"]
    }
  }
}
```

#### 应用配置 (.myworkflow/app_config.json)

应用配置文件包含工作流默认参数和系统设置：

```json
{
  "workflows": {
    "git_log": {
      "output_path": "logs/git.log",
      "git_args": ["log", "--oneline"],
      "append": false,
      "cwd": "."
    }
  }
}
```

## 📋 工作流管理

### 工作流模板初始化

MyWorkflow 提供了便捷的工作流模板初始化功能，让您可以快速创建新的工作流文件：

#### 查看可用模板

```bash
# 列出所有可用的工作流模板
myworkflow workflow-init list-templates

# 查看特定模板的详细信息
myworkflow workflow-init template-info simple_sequence
```

#### 从模板创建工作流

```bash
# 使用模板创建工作流
myworkflow workflow-init init --template simple_sequence --name my-workflow

# 创建工作流到指定目录
myworkflow workflow-init init --template git_workflow --name git-analysis --output-dir custom/
```

#### 创建自定义工作流

```bash
# 列出所有可用任务
myworkflow workflow-init list-tasks

# 使用指定任务创建自定义工作流
myworkflow workflow-init init --name custom-workflow --tasks echo,shell,git_command

# 创建包含多个任务的复杂工作流
myworkflow workflow-init init --name file-processor --tasks read_file,json_process,write_file
```

#### 检查工作流状态

```bash
# 检查工作流目录和文件状态
myworkflow workflow-init status
```

#### 可用模板

- **simple_sequence**: 基础顺序执行工作流，适合简单的任务链
- **git_workflow**: Git 操作工作流模板，包含常用的 Git 命令和日志处理
- **file_processing**: 文件处理工作流模板，适合文件读取、处理和写入操作

#### 模板使用示例

1. **创建简单的通知工作流**：
   ```bash
   myworkflow workflow-init init --template simple_sequence --name daily-notification
   ```

2. **创建 Git 分析工作流**：
   ```bash
   myworkflow workflow-init init --template git_workflow --name git-analysis
   ```

3. **创建自定义数据处理工作流**：
   ```bash
   myworkflow workflow-init init --name data-processor --tasks read_file,csv_process,write_file
   ```

### 工作流概述

MyWorkflow 支持两种工作流定义方式：
1. **新格式配置文件**：丰富的元数据和步骤定义（推荐）
2. **传统参数文件**：简单的任务参数映射

### 工作流基本操作

#### 列出所有工作流
```bash
myworkflow workflow list
```

#### 查看工作流详情
```bash
myworkflow workflow info <workflow_name>
```

#### 按名称执行工作流
```bash
myworkflow workflow run-by-name <workflow_name>
```

#### 传统方式执行工作流
```bash
myworkflow workflow run task1 task2 --parameters workflow.json
```

### 新格式工作流配置

在 `.myworkflow/workflows/` 目录下创建工作流配置文件：

```json
{
  "name": "git_log_notify",
  "version": "1.0.0",
  "description": "获取Git日志并发送桌面通知",
  "author": "MyWorkflow",
  "tags": ["git", "notification", "log"],
  "entry_step": "git_command",
  "steps": {
    "git_command": {
      "task": "git_command",
      "description": "获取最近10条Git提交日志",
      "next": "write_file",
      "parameters": {
        "command": "log",
        "args": ["--oneline", "-10"]
      }
    },
    "write_file": {
      "task": "write_file",
      "description": "将Git日志保存到临时文件",
      "next": "desktop_notification",
      "parameters": {
        "file_path": "/tmp/git-log.txt",
        "content": "{{git_command.output}}",
        "mode": "w"
      }
    },
    "desktop_notification": {
      "task": "desktop_notification",
      "description": "发送包含Git日志内容的桌面通知",
      "parameters": {
        "title": "Git Log 完成",
        "message": "Git 日志已保存到 /tmp/git-log.txt\n{{git_command.output}}"
      }
    }
  },
  "timeout": 300,
  "environment": {
    "GIT_PAGER": "cat"
  },
  "variables": {
    "log_file_path": "/tmp/git-log.txt"
  },
  "metadata": {
    "created_at": "2024-01-01",
    "updated_at": "2024-01-01"
  }
}
```

#### 配置文件字段说明

- **name**: 工作流唯一标识符
- **version**: 版本号
- **description**: 工作流描述
- **author**: 作者信息
- **tags**: 标签列表，便于分类
- **entry_step**: 入口步骤名称
- **steps**: 步骤定义对象
  - **task**: 要执行的任务名称
  - **description**: 步骤描述
  - **next**: 下一个步骤（可选）
  - **parameters**: 任务参数
  - **condition**: 执行条件（可选）
  - **timeout**: 步骤超时时间（可选）
  - **retry_count**: 重试次数（可选）
- **timeout**: 全局超时时间
- **environment**: 环境变量
- **variables**: 自定义变量
- **metadata**: 元数据信息

#### 变量引用

在参数中可以引用其他步骤的输出：
```json
{
  "content": "{{previous_step.output}}",
  "message": "处理完成：{{git_command.output}}"
}
```

### 传统格式工作流

创建 `workflow.json` 参数文件：
```json
{
  "echo": {
    "text": "开始处理"
  },
  "git_command": {
    "command": "log",
    "args": ["--oneline", "-5"]
  },
  "desktop_notification": {
    "title": "任务完成",
    "message": "Git 日志处理完成"
  }
}
```

执行传统工作流：
```bash
myworkflow workflow run echo git_command desktop_notification --parameters workflow.json
```

### 工作流示例

#### 示例1：Git 日志通知
```bash
# 执行预定义的 git 日志通知工作流
myworkflow workflow run-by-name git_log_notify
```

#### 示例2：多分支 Git 分析
```bash
# 执行多分支 Git 日志分析工作流
myworkflow workflow run-by-name multi_branch_git_log
```

#### 示例3：自定义文件处理工作流
创建 `file_process.json`：
```json
{
  "name": "file_process",
  "description": "文件处理工作流",
  "entry_step": "read_file",
  "steps": {
    "read_file": {
      "task": "read_file",
      "next": "text_process",
      "parameters": {
        "path": "input.txt"
      }
    },
    "text_process": {
      "task": "text_process",
      "next": "write_file",
      "parameters": {
        "operation": "upper",
        "text": "{{read_file.content}}"
      }
    },
    "write_file": {
      "task": "write_file",
      "parameters": {
        "path": "output.txt",
        "content": "{{text_process.result}}"
      }
    }
  }
}
```

## 🎯 基本用法

### CLI 命令

```bash
# 查看帮助
myworkflow --help

# 任务管理
myworkflow task list                    # 列出所有任务
myworkflow task run git_log_analysis --repository-path . # 执行Git日志分析任务

# 工作流执行
myworkflow workflow run git_commit_workflow
myworkflow workflow git-log --output logs/git.log

# 自然语言解析
myworkflow interpret "执行 echo 输出你好" --execute

# 事件监听
myworkflow events watch --path .

# 交互式模式
myworkflow interactive
```

### 增强版交互式 Shell

启动交互式 shell：
```bash
mw  # 或 myworkflow interactive
```

#### 交互式命令选择器

1. **进入命令选择器**：输入 `/`
2. **导航命令**：使用 ↑↓ 方向键浏览命令，`Tab` 填入选中的命令（不会立即执行）
3. **添加参数**：命令需要参数时会自动给出候选列表，可继续用 ↑↓/`Tab` 选择，或直接输入字符筛选
4. **执行命令**：按 `Enter` 执行；按 `Esc` 取消返回

#### 交互示例

```
╭─────────────────────────────────── Welcome ───────────────────────────────────╮
│                                                                              │
│                       🚀 MyWorkflow Interactive Shell                        │
│                                                                              │
│                          ✨ 智能工作流自动化工具 ✨                          │
│                                                                              │
│              📋 Ready for automation | Type /help for commands               │
╰──────────────────────────────────────────────────────────────────────────────╯

╭─[MyWorkflow]
╰─➤ /                    # 进入命令选择器

# 命令选择器界面
┌─ 📋 Available Commands ─┐
│ ⚡ /task list           │
│ 📝 /task run            │
│ 📝 /workflow run        │
│ ⚡ /events watch        │
└─────────────────────────┘

╭─[MyWorkflow]
╰─➤ /task run            # 命令已填入，自动列出任务候选

╭─[MyWorkflow]
╰─➤ /task run echo -p text="Hello World"  # 通过 Tab/过滤选中参数后执行
```

#### 输入模式

- **斜杠命令**：`/task list`、`/workflow run` 等，参数候选会自动出现
- **自然语言**：`执行 echo 输出你好`（自动调用 interpret 并执行）
- **交互选择**：单独输入 `/` 查看可用命令，可使用 Tab 衔接命令与参数
- **状态提示**：过程中实时显示旋转进度、耗时统计以及可能的修复建议

## 📋 内置任务

### 通用任务

#### echo - 消息回显
```bash
myworkflow task run echo --text "Hello World"
```

#### shell - 执行 Shell 命令
```bash
myworkflow task run shell --command "ls -la"
```

### 文件操作

#### write_file - 写入文件
```bash
myworkflow task run write_file --path output.txt --content "Hello"
```

#### read_file - 读取文件
```bash
myworkflow task run read_file --path input.txt
```

#### list_directory - 列出目录
```bash
myworkflow task run list_directory --path .
```

#### copy_file - 复制文件
```bash
myworkflow task run copy_file --source input.txt --destination backup.txt
```

#### move_file - 移动文件
```bash
myworkflow task run move_file --source old.txt --destination new.txt
```

#### delete_file - 删除文件
```bash
myworkflow task run delete_file --path unwanted.txt
```

### Git 操作

#### git_command - 执行 Git 命令
```bash
myworkflow task run git_command --args "status"
```

#### git_status - 获取 Git 状态
```bash
myworkflow task run git_status
```

### 网络操作

#### http_request - HTTP 请求
```bash
myworkflow task run http_request --url "https://api.github.com/user" --method GET
```

#### download_file - 下载文件
```bash
myworkflow task run download_file --url "https://example.com/file.zip" --destination "./downloads/file.zip"
```

#### check_url - 检查 URL
```bash
myworkflow task run check_url --url "https://example.com"
```

### 数据处理

#### json_process - JSON 处理
```bash
myworkflow task run json_process --operation extract --json_path "$.data[0].name"
```

#### csv_process - CSV 处理
```bash
myworkflow task run csv_process --operation read --input_file data.csv
```

#### text_process - 文本处理
```bash
myworkflow task run text_process --operation regex_find --pattern "\d+"
```

### 系统操作

#### env_var - 环境变量管理
```bash
myworkflow task run env_var --operation get --name PATH
```

#### process_mgmt - 进程管理
```bash
myworkflow task run process_mgmt --operation list --pattern python
```

#### system_info - 系统信息
```bash
myworkflow task run system_info --info_type cpu
```

#### service_mgmt - 服务管理
```bash
myworkflow task run service_mgmt --operation start --command "python -m http.server 8000"
```

#### desktop_notification - 桌面通知
```bash
myworkflow task run desktop_notification --title "任务完成" --message "工作流执行成功"
```

## 🎨 工作流使用

### 预定义任务

#### Git 日志分析
```bash
myworkflow task run git_log_analysis --repository-path . --format oneline
```

#### 多分支 Git 日志
```bash
myworkflow task run multi_branch_git_log --repository-path . --output-directory ./logs
```

### 自定义工作流

创建 `workflow.json` 文件定义工作流参数：

```json
{
  "echo": {
    "text": "开始工作流"
  },
  "shell": {
    "command": ["echo", "工作流执行完成"]
  }
}
```

执行工作流：
```bash
myworkflow workflow run echo shell --parameters workflow.json
```

### 任务配置

在 `configs/app_config.json` 中预设任务默认参数：

```json
{
  "tasks": {
    "git_log_analysis": {
      "repository_path": ".",
      "format": "oneline",
      "max_count": 100,
      "include_stats": false
    },
    "desktop_notification": {
      "timeout": 5000,
      "urgency": "normal"
    }
  },
  "global": {
    "default_timeout": 300,
    "max_parallel_tasks": 5,
    "workflow_directory": "./workflow",
    "log_level": "INFO"
  }
}
```

## 🔍 事件监听

### 文件系统事件监听

监听当前目录的文件变化：
```bash
myworkflow events watch --path .
```

监听特定目录：
```bash
myworkflow events watch --path /path/to/watch
```

### 事件触发工作流

配置事件触发器（在 `configs/app_config.json` 中）：

```json
{
  "events": {
    "file_changed": {
      "patterns": ["*.py", "*.md"],
      "workflow": "lint_and_test",
      "debounce_seconds": 2
    }
  }
}
```

## 🛠️ 故障排除

### 常见问题

#### 1. LLM 解析失败
**问题**：自然语言解析不工作
**解决**：
- 检查 `.env` 中的 `MYWORKFLOW_LLM_API_KEY` 是否正确
- 验证网络连接和 API 地址
- 系统会自动回退到规则匹配

#### 2. MCP 工具不可用
**问题**：MCP 相关功能报错
**解决**：
- 检查 `MYWORKFLOW_MCP_CONFIG` 指向的配置文件是否存在
- 验证 MCP 服务器是否正确启动
- 查看日志获取详细错误信息

#### 3. 任务执行失败
**问题**：任务执行返回错误
**解决**：
- 检查任务参数是否正确
- 验证文件路径和权限
- 查看详细错误信息和日志

#### 4. 工作流执行失败
**问题**：工作流无法找到或执行失败
**解决**：
- 使用 `myworkflow workflow list` 确认工作流已正确加载
- 检查工作流配置文件格式是否正确（JSON语法）
- 验证工作流中引用的任务名称是否存在（使用 `myworkflow task list` 查看）
- 确认参数名称与任务定义匹配
- 检查 `.myworkflow/workflows/` 目录是否存在且可访问

#### 5. 工作流参数传递问题
**问题**：工作流中的参数没有正确传递给任务
**解决**：
- 检查参数名称是否与任务的 Pydantic 模型字段匹配
- 确认参数类型正确（字符串、数字、布尔值、列表等）
- 对于路径参数，使用相对路径或确保绝对路径存在
- 查看任务执行日志了解具体的参数验证错误

#### 6. 工作流初始化问题
**问题**：从模板创建的工作流无法运行
**解决**：
- 使用 `myworkflow workflow-init status` 检查工作流目录状态
- 确认生成的工作流文件中的任务名称都存在
- 检查生成的参数是否需要根据实际情况调整
- 对于文件路径参数，确保指向的文件存在或路径可写

### 日志查看

启用详细日志：
```bash
MYWORKFLOW_LOG_LEVEL=DEBUG myworkflow task run echo --text "test"
```

## 📞 获取帮助

- **命令帮助**：`myworkflow --help` 或 `myworkflow COMMAND --help`
- **交互式帮助**：在交互模式中输入 `/help`
- **文档**：查看 [开发指南](开发指南.md) 和 [架构设计](architecture.md)
- **问题反馈**：创建 GitHub Issue

---

**MyWorkflow CLI** - 让工作流编排变得简单而强大！ 🚀
