# MyWorkflow CLI （中文版）

一个基于 Typer 的现代化工作台 CLI，整合日常自动化流程，支持 LLM 意图解析、LangGraph 工作流调度、MCP 工具调用以及事件驱动触发。

## 📚 文档导航

- [架构设计](docs/architecture.md) - 系统架构和模块设计
- [核心概念](docs/concepts.md) - 任务与工作流概念及开发指南
- [使用指南](docs/user-guide.md) - 用户配置和使用说明
- [开发指南](docs/developer-guide.md) - 开发和定制指南
- [功能演示](docs/FEATURE_DEMO.md) - 交互式CLI功能展示

## 快速开始

```bash
uv sync
cp .env.example .env  # 填写实际配置
uv run myworkflow --help  # 可通过 `uv run mw` 或 `.venv/bin/mw` 使用交互模式
```

按照 `.env.example` 填写 `.env` 文件（若未提供 API Key 将自动回退规则解析），例如：

```env
MYWORKFLOW_LLM_API_KEY=sk-...
MYWORKFLOW_LLM_MODEL=deepseek-chat
MYWORKFLOW_LLM_BASE_URL=https://api.deepseek.com/v1
MYWORKFLOW_MCP_CONFIG=./.myworkflow/mcp_config.json
MYWORKFLOW_CONFIG_FILE=./.myworkflow/app_config.json
```

配置文件现在统一管理在 `.myworkflow/` 目录下，结构更加清晰：

```
.myworkflow/
├── app_config.json      # 应用配置
├── mcp_config.json      # MCP 服务器配置
└── workflows/           # 工作流定义目录
    ├── git-log-notify.json
    ├── multi-branch-git-log.json
    └── custom_workflow.json
```

MCP 配置格式符合 [`mcp-use`](https://github.com/mcp-use/mcp-use) 最新文档。

工作流默认参数（如 git 日志输出路径）现在存储在 `.myworkflow/app_config.json` 中，CLI 命令会自动读取配置。

## 配置管理

自动初始化配置文件：

```bash
# 初始化所有配置文件
uv run myworkflow config init

# 检查配置状态
uv run myworkflow config status

# 仅自动初始化缺失的配置
uv run myworkflow config auto-init
```

## 工作流模板初始化

快速从模板或自定义任务列表创建新工作流：

```bash
# 列出可用的工作流模板
uv run myworkflow workflow-init list-templates

# 列出可用于自定义工作流的任务
uv run myworkflow workflow-init list-tasks

# 查看模板详细信息
uv run myworkflow workflow-init template-info simple_sequence

# 从模板初始化工作流
uv run myworkflow workflow-init init --template simple_sequence --name my-workflow

# 使用指定任务创建自定义工作流
uv run myworkflow workflow-init init --name custom-workflow --tasks echo,shell,git_command

# 检查工作流目录状态
uv run myworkflow workflow-init status
```

可用模板：
- **simple_sequence**: 基础顺序执行工作流
- **git_workflow**: Git 操作工作流模板
- **file_processing**: 文件处理工作流模板

### 通过 pipx 全局安装

```bash
pipx install --include-deps .
```

完成 pipx 安装后即可全局使用：

```bash
mw             # 进入交互式命令行
mw task list   # 也可继续使用 Typer 子命令
```

交互模式提示：

- **命令面板（`/`）**：使用 ↑↓ 浏览，按 `Tab` 填入选中命令（不会立即执行），`Enter` 执行，`Esc` 取消。
- **上下文参数补全**：选择需要参数的命令（如 `/task run`）后，会列出所有可用的任务/工作流/模板名称，可继续用 ↑↓/`Tab` 选择，输入任意字符会即时过滤。
- **斜杠快捷方式**：以 `/` 开头执行 Typer 子命令（`/task list`、`/workflow run-by-name`），也可以直接输入自然语言（如 `执行 echo 输出你好`）触发 interpret。
- **状态与提示**：执行时显示进度指示和耗时统计，若命令拼写错误会给出相近名称与后续修复建议。

命令行体验增强：

- 所有 Typer 子命令（如 `myworkflow task run`、`myworkflow workflow info`）都支持名称补全，绝大多数终端下按 `Tab` 即可查看候选。
- 当输入的任务/工作流/模板不存在时，会提示最相近的名称，并附上下一步指导（例如建议先运行 `myworkflow task list`）。
- 任务执行、工作流运行、模板初始化等耗时操作会显示旋转指示器和耗时摘要，便于掌握进度。

## 核心能力

- 现代 CLI：基于 Typer，自动生成帮助、类型提示与补全
- **增强版交互式命令行**：命令面板、上下文补全与实时执行状态反馈
- 任务注册中心：借助 Pydantic 校验输入，LangGraph 负责工作流编排
- 自然语言入口：默认接入 DeepSeek（兼容 OpenAI 协议），并提供规则匹配回退
- MCP 集成：通过 `mcp-use` 客户端执行外部工具
- 通用 Git 与文件操作任务，便于快速组合自动化流程
- 事件监听：结合 `watchdog` 监控文件系统事件并触发任务

## 使用示例

### 基础命令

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

### 工作流管理

列出所有可用工作流：

```bash
uv run myworkflow workflow list
```

查看工作流详细信息：

```bash
uv run myworkflow workflow info git_log_notify
```

按名称执行工作流：

```bash
uv run myworkflow workflow run-by-name git_log_notify
uv run myworkflow workflow run-by-name multi_branch_git_log
```

串行工作流示例（传统方式）：

```bash
uv run myworkflow workflow run echo shell --parameters workflow.json
```

导出 Git 提交记录：

```bash
uv run myworkflow task run git_log_analysis --repository-path . --format oneline
```

### 工作流配置文件

新的工作流配置格式支持丰富的元数据和步骤定义。将配置文件放在 `.myworkflow/workflows/` 目录下：

**重要提示**：工作流中的参数名称必须与任务的 Pydantic 模型字段完全匹配。例如：
- `echo` 任务需要 `text` 参数
- `shell` 任务需要 `command` 参数  
- `read_file` 任务需要 `path` 参数
- `write_file` 任务需要 `file_path` 和 `content` 参数

如果参数名称不匹配，工作流执行时会失败。可以使用 `uv run myworkflow task list` 查看所有可用任务及其参数要求。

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
  "environment": {},
  "variables": {},
  "metadata": {}
}
```

传统 `workflow.json` 参数文件示例：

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

### 增强版交互式命令行

启动交互式命令行：

```bash
uv run mw
# 或直接
mw
```

**交互式命令选择器：**
1. 输入 `/` 进入命令选择器
2. 使用 ↑↓ 方向键在命令间导航
3. 按 `Tab` 填入选中的命令（不立即执行）
4. 根据需要添加参数
5. 按 `Enter` 执行

**交互示例：**
```
╭─[MyWorkflow]
╰─➤ /                    # 进入命令选择器
# 命令选择器打开，显示分类的命令
# 使用 ↑↓ 导航，Tab 选择
╭─[MyWorkflow]
╰─➤ /task run            # 命令已填入，等待参数
╭─[MyWorkflow]
╰─➤ /task run echo -p text="你好，世界"
# 按 Enter 执行

# 工作流相关命令
╭─[MyWorkflow]
╰─➤ /workflow list       # 列出所有工作流
╭─[MyWorkflow]
╰─➤ /workflow info git_log_notify  # 查看工作流详情
╭─[MyWorkflow]
╰─➤ /workflow run-by-name git_log_notify  # 执行工作流

# 工作流初始化命令
╭─[MyWorkflow]
╰─➤ /workflow-init list-templates  # 列出可用模板
╭─[MyWorkflow]
╰─➤ /workflow-init init --template simple_sequence --name test  # 从模板创建
```

所有运行时配置均来源于 `.env`，如需启用 MCP 工具，请确保 `.env` 中的
`MYWORKFLOW_MCP_CONFIG` 指向 `.myworkflow/mcp_config.json` 配置文件，并根据官方文档启动
对应的 MCP 服务器。
