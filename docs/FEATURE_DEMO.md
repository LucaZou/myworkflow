# MyWorkflow 增强交互CLI功能演示

## 🚀 新功能概览

我们成功优化了MyWorkflow CLI的交互体验，提供了类似Claude Code的现代交互界面：

### ✨ 主要特性

1. **精美界面设计**
   - 现代化欢迎横幅
   - 彩色状态栏和提示信息
   - 分类清晰的命令显示

2. **智能交互式命令选择器**
   - 输入 `/` 进入命令面板
   - 使用 ↑↓ 方向键浏览命令
   - 按 `Tab` 填入命令或参数（不会立即执行）
   - `Enter` 执行，`Esc` 取消

3. **上下文自动补全**
   - 命令与参数实时建议
   - 需要参数的命令会弹出候选列表（任务、工作流、模板等）
   - `Tab` 接受当前候选，输入字符即可过滤

4. **简化操作流程**
   - 无需记忆完整命令格式
   - 交互式选择减少输入错误
   - 支持参数灵活添加

## 🎯 使用示例

### 启动交互模式

```bash
uv run mw
# 或
mw
```

### 交互式命令选择流程

```
╭────────────────────────────────── Welcome ───────────────────────────────────╮
│                                                                              │
│                       🚀 MyWorkflow Interactive Shell                        │
│                                                                              │
│                          ✨ 智能工作流自动化工具 ✨                          │
│                                                                              │
│              📋 Ready for automation | Type /help for commands               │
│                                                                              │
╰──────────────────────────── Press Ctrl+C to exit ────────────────────────────╯

╭─[MyWorkflow]
╰─➤ /                    # 输入 / 进入命令选择器
```

### 命令选择器界面

```
命令选择器 - 使用 ↑↓ 导航，Tab 填入，Enter 执行，Esc 取消

Task Management
▶ /task list           ⚡  # 当前选中，可直接执行
  /task run            📝 # 需要参数
  /interpret           📝

Workflow Operations
  /workflow run        📝
  /workflow info       📝

Event Handling
  /events watch          ⚡  # 可直接执行

过滤器: 无 | ↑↓ 导航 | Tab 填入 | Enter 执行 | Esc 取消 | 输入字符过滤
```

### 完整操作流程

1. **进入命令选择器**
   ```
   ╭─[MyWorkflow]
   ╰─➤ /
   ```

2. **导航选择命令**
   - 使用 ↓ 键移动到 `/task run`
   - 按 Tab 填入命令（不会立即执行）

3. **添加参数**
   ```
   ╭─[MyWorkflow]
   ╰─➤ /task run
   # Shell 自动列出任务，使用 ↑↓/Tab 或输入首字母筛选
   ╭─[MyWorkflow]
   ╰─➤ /task run echo -p text="你好，世界"
   ```

4. **执行命令**
   - 按 Enter 执行完整命令

## 🎨 界面特色

### 欢迎界面
- 🚀 动态图标和标题
- ✨ 精美的边框设计
- 📋 清晰的状态提示

### 命令分类显示
- **Task Management**: 任务管理相关命令
- **Workflow Operations**: 工作流操作命令（包含新的工作流管理功能）
- **Event Handling**: 事件处理命令
- **System**: 系统命令

### 智能标识
- ⚡ 可直接执行的命令
- 📝 需要额外参数的命令（会唤起上下文补全）

## 🆕 新增工作流管理功能

### 工作流命令演示

#### 1. 列出所有工作流
```bash
# 命令行方式
myworkflow workflow list

# 交互式方式
╭─[MyWorkflow]
╰─➤ /workflow list
```

**输出示例**：
```
可用工作流:
1. git_log_notify (v1.0.0) - Git 日志分析和桌面通知工作流
   作者: MyWorkflow Team
   标签: git, notification, analysis

2. multi_branch_git_log (v1.0.0) - 多分支 Git 日志分析工作流
   作者: MyWorkflow Team
   标签: git, multi-branch, analysis
```

#### 2. 查看工作流详情
```bash
# 命令行方式
myworkflow workflow info git_log_notify

# 交互式方式
╭─[MyWorkflow]
╰─➤ /workflow info git_log_notify
```

**输出示例**：
```
工作流详情: git_log_notify
版本: 1.0.0
描述: Git 日志分析和桌面通知工作流
作者: MyWorkflow Team
标签: git, notification, analysis

步骤详情:
1. git_command (git_command)
   描述: 获取 Git 日志
   下一步: write_file

2. write_file (write_file)
   描述: 保存日志到文件
   下一步: notification

3. notification (desktop_notification)
   描述: 显示桌面通知
   下一步: 无
```

#### 3. 执行工作流
```bash
# 命令行方式
myworkflow workflow run-by-name git_log_notify

# 交互式方式
╭─[MyWorkflow]
╰─➤ /workflow run-by-name git_log_notify
```

**执行过程示例**：
```
开始执行工作流: git_log_notify
✓ 步骤 git_command 执行成功
✓ 步骤 write_file 执行成功  
✓ 步骤 notification 执行成功
工作流执行完成
```

### 新格式工作流配置示例

#### 完整工作流配置
```json
{
  "name": "git_log_notify",
  "version": "1.0.0",
  "description": "Git 日志分析和桌面通知工作流",
  "author": "MyWorkflow Team",
  "tags": ["git", "notification", "analysis"],
  "entry_step": "git_command",
  "steps": {
    "git_command": {
      "task": "git_command",
      "description": "获取 Git 日志",
      "next": "write_file",
      "parameters": {
        "command": "log",
        "args": ["--oneline", "-10"]
      }
    },
    "write_file": {
      "task": "write_file",
      "description": "保存日志到文件",
      "next": "notification",
      "parameters": {
        "file_path": "/tmp/git-log.txt",
        "content": "{{git_command.output}}",
        "mode": "w"
      }
    },
    "notification": {
      "task": "desktop_notification",
      "description": "显示桌面通知",
      "parameters": {
        "title": "Git Log 完成",
        "message": "Git 日志已保存到 /tmp/git-log.txt\n\n内容预览:\n{{git_command.output}}"
      }
    }
  },
  "timeout": 300
}
```

#### 交互式命令选择器中的工作流命令

```
命令选择器 - 使用 ↑↓ 导航，Tab 填入，Enter 执行，Esc 取消

Task Management
  /task list           ⚡
  /task run <name>     📝

Workflow Operations
▶ /workflow list       ⚡  # 新增：列出所有工作流
  /workflow info <name> 📝  # 新增：查看工作流详情
  /workflow run-by-name <name> 📝  # 新增：按名称执行工作流
  /workflow run <tasks...> 📝

Event Handling
  /events watch        ⚡

过滤器: 无 | ↑↓ 导航 | Tab 填入 | Enter 执行 | Esc 取消 | 输入字符过滤
```

## 🔧 技术实现

### 核心组件

1. **InteractiveCommandSelector**: 交互式命令选择器
2. **CommandCompleter**: 智能命令补全
3. **Rich Console**: 现代化界面渲染
4. **Prompt Toolkit**: 高级输入处理

### 交互逻辑

```python
# 简化的交互流程
user_input = "/"                    # 用户输入 /
selected_cmd = command_selector()   # 显示选择器，返回选中命令
final_command = selected_cmd + params  # 用户添加参数
execute_command(final_command)      # 执行完整命令
```

## 🎉 用户体验提升

### 传统方式 vs 增强方式

| 传统方式 | 增强方式 |
|---------|---------|
| 需要记忆完整命令格式 | 交互式选择，无需记忆 |
| 容易输入错误 | 减少输入错误 |
| 命令发现困难 | 分类清晰展示 |
| 参数格式复杂 | 灵活参数添加 |
| 界面单调 | 现代化彩色界面 |

### 效率提升
- 🔍 快速命令发现
- ⚡ 减少输入时间
- 🎯 降低错误率
- 📊 更好的可视化体验

## 🚀 未来扩展

- [ ] 命令历史记录
- [ ] 自定义命令别名
- [ ] 更丰富的命令描述
- [ ] 搜索过滤功能
- [ ] 主题自定义

---

**MyWorkflow CLI** 现在提供了现代化、用户友好的交互体验，让工作流自动化变得更加简单高效！ 🎊

## 🚀 功能演示

### 1. 任务执行

#### Git 日志分析
```bash
# 基本用法
myworkflow task run git_log_analysis --repository-path .

# 指定格式和数量
myworkflow task run git_log_analysis --repository-path . --format oneline --max-count 50
```

#### 多分支 Git 日志
```bash
myworkflow task run multi_branch_git_log --repository-path . --output-directory ./logs
```
