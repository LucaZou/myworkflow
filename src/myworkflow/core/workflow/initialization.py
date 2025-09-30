"""Workflow initialization module.

This module provides functionality to automatically generate workflow template files
during initialization, making it easier for users to create custom workflows.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..registry import global_task_registry


def _get_workflow_templates() -> Dict[str, Dict[str, Any]]:
    """获取预定义的工作流模板"""
    return {
        "simple_sequence": {
            "name": "simple_sequence",
            "version": "1.0.0",
            "description": "简单的顺序执行工作流模板",
            "author": "MyWorkflow",
            "tags": ["template", "sequence"],
            "entry_step": "step1",
            "steps": {
                "step1": {
                    "task_name": "echo",
                    "description": "输出开始消息",
                    "next_steps": ["step2"],
                    "parameters": {
                        "text": "工作流开始执行"
                    }
                },
                "step2": {
                    "task_name": "shell",
                    "description": "执行系统命令",
                    "next_steps": [],
                    "parameters": {
                        "command": ["echo", "工作流执行完成"]
                    }
                }
            },
            "timeout": 60,
            "variables": {
                "start_message": "工作流开始执行",
                "end_message": "工作流执行完成"
            }
        },
        
        "git_workflow": {
            "name": "git_workflow",
            "version": "1.0.0", 
            "description": "Git 操作工作流模板",
            "author": "MyWorkflow",
            "tags": ["template", "git"],
            "entry_step": "git_status",
            "steps": {
                "git_status": {
                    "task": "git_command",
                    "description": "检查 Git 状态",
                    "next": "git_log",
                    "parameters": {
                        "command": "status",
                        "args": ["--porcelain"]
                    }
                },
                "git_log": {
                    "task": "git_command", 
                    "description": "获取 Git 日志",
                    "next": "notification",
                    "parameters": {
                        "command": "log",
                        "args": ["--oneline", "-{{variables.log_count}}"]
                    }
                },
                "notification": {
                    "task": "desktop_notification",
                    "description": "显示完成通知",
                    "parameters": {
                        "title": "Git 操作完成",
                        "message": "Git 状态检查和日志获取已完成"
                    }
                }
            },
            "timeout": 120,
            "variables": {
                "log_count": "10"
            }
        },
        
        "file_processing": {
            "name": "file_processing",
            "version": "1.0.0",
            "description": "文件处理工作流模板",
            "author": "MyWorkflow", 
            "tags": ["template", "file"],
            "entry_step": "read_file",
            "steps": {
                "read_file": {
                    "task": "read_file",
                    "description": "读取输入文件",
                    "next": "process_content",
                    "parameters": {
                        "file_path": "{{variables.input_file}}"
                    }
                },
                "process_content": {
                    "task": "echo",
                    "description": "处理文件内容",
                    "next": "write_output",
                    "parameters": {
                        "text": "处理文件内容: {{read_file.output}}"
                    }
                },
                "write_output": {
                    "task": "write_file",
                    "description": "写入输出文件",
                    "parameters": {
                        "file_path": "{{variables.output_file}}",
                        "content": "处理结果: {{read_file.output}}",
                        "mode": "w"
                    }
                }
            },
            "timeout": 180,
            "variables": {
                "input_file": "./input.txt",
                "output_file": "./output.txt"
            }
        }
    }


def _get_available_tasks() -> List[Dict[str, Any]]:
    """获取所有可用任务的信息"""
    tasks = []
    
    try:
        for task_spec in global_task_registry.tasks():
            task_info = {
                "name": task_spec.name,
                "description": getattr(task_spec, 'description', ''),
                "parameters": {}
            }
            
            # 尝试获取参数模型信息
            if hasattr(task_spec, 'ParametersModel') and task_spec.ParametersModel:
                try:
                    # 获取参数字段信息
                    fields = task_spec.ParametersModel.model_fields
                    for field_name, field_info in fields.items():
                        # 提供示例参数值
                        if field_info.annotation == str:
                            if 'path' in field_name.lower() or 'file' in field_name.lower():
                                task_info["parameters"][field_name] = "./example.txt"
                            elif 'command' in field_name.lower():
                                task_info["parameters"][field_name] = "echo"
                            elif 'message' in field_name.lower() or 'text' in field_name.lower():
                                task_info["parameters"][field_name] = "示例文本"
                            else:
                                task_info["parameters"][field_name] = "示例值"
                        elif field_info.annotation == int:
                            task_info["parameters"][field_name] = 1
                        elif field_info.annotation == bool:
                            task_info["parameters"][field_name] = True
                        elif field_info.annotation == list or str(field_info.annotation).startswith('typing.List'):
                            if 'command' in field_name.lower():
                                task_info["parameters"][field_name] = ["echo", "Hello World"]
                            else:
                                task_info["parameters"][field_name] = ["示例项"]
                        else:
                            task_info["parameters"][field_name] = "示例值"
                            
                except Exception:
                    # 如果获取参数信息失败，使用空参数
                    pass
                    
            tasks.append(task_info)
            
    except Exception:
        # 如果获取任务列表失败，返回基础任务
        tasks = [
            {"name": "echo", "description": "输出消息", "parameters": {"text": "Hello World"}},
            {"name": "shell", "description": "执行命令", "parameters": {"command": ["echo", "Hello"]}},
            {"name": "write_file", "description": "写入文件", "parameters": {"file_path": "./output.txt", "content": "内容", "mode": "w"}},
        ]
    
    return tasks


def _create_custom_workflow_template(name: str, tasks: List[str], description: str = "") -> Dict[str, Any]:
    """根据指定的任务列表创建自定义工作流模板"""
    if not tasks:
        raise ValueError("任务列表不能为空")
    
    # 获取可用任务信息
    available_tasks = {task["name"]: task for task in _get_available_tasks()}
    
    steps = {}
    current_time = datetime.now().isoformat()
    
    for i, task_name in enumerate(tasks):
        step_name = f"step_{i+1}_{task_name}"
        
        # 获取任务信息
        task_info = available_tasks.get(task_name, {
            "name": task_name,
            "description": f"执行 {task_name} 任务",
            "parameters": {}
        })
        
        step_config = {
            "task_name": task_name,
            "description": task_info.get("description", f"执行 {task_name} 任务"),
            "parameters": task_info.get("parameters", {}),
            "next_steps": []
        }
        
        # 设置下一步
        if i < len(tasks) - 1:
            next_task = tasks[i + 1]
            next_step_name = f"step_{i+2}_{next_task}"
            step_config["next_steps"] = [next_step_name]
        
        steps[step_name] = step_config
    
    return {
        "name": name,
        "version": "1.0.0",
        "description": description or f"自定义工作流：{' -> '.join(tasks)}",
        "author": "MyWorkflow",
        "tags": ["custom"],
        "entry_step": f"step_1_{tasks[0]}",
        "steps": steps,
        "timeout": 300,
        "variables": {},
        "created_at": current_time,
        "updated_at": current_time
    }


def ensure_workflow_directory(base_path: Optional[Path] = None) -> Path:
    """确保工作流目录存在"""
    from ..config.paths import get_config_directory
    
    config_dir = get_config_directory()
    workflow_dir = config_dir / "workflows"
    workflow_dir.mkdir(parents=True, exist_ok=True)
    return workflow_dir


def init_workflow_template(
    workflow_dir: Path, 
    template_name: str, 
    output_name: Optional[str] = None,
    force: bool = False
) -> Tuple[bool, Path]:
    """初始化预定义的工作流模板
    
    Args:
        workflow_dir: 工作流目录路径
        template_name: 模板名称
        output_name: 输出文件名（不含扩展名），默认使用模板名称
        force: 是否强制覆盖已存在的文件
        
    Returns:
        Tuple[bool, Path]: (是否创建了新文件, 工作流文件路径)
    """
    templates = _get_workflow_templates()
    
    if template_name not in templates:
        available = ", ".join(templates.keys())
        raise ValueError(f"未知的模板名称 '{template_name}'。可用模板: {available}")
    
    ensure_workflow_directory(workflow_dir)
    
    # 确定输出文件名
    if output_name is None:
        output_name = template_name
    
    workflow_path = workflow_dir / f"{output_name}.json"
    
    # 检查文件是否存在
    file_existed = workflow_path.exists()
    
    if file_existed and not force:
        return False, workflow_path
    
    # 获取模板并写入文件
    template_config = templates[template_name].copy()
    
    # 如果输出名称不同，更新工作流名称
    if output_name != template_name:
        template_config["name"] = output_name
    
    # 更新时间戳
    current_time = datetime.now().isoformat()
    template_config["created_at"] = current_time
    template_config["updated_at"] = current_time
    
    with open(workflow_path, 'w', encoding='utf-8') as f:
        json.dump(template_config, f, indent=2, ensure_ascii=False)
    
    return True, workflow_path


def init_custom_workflow(
    workflow_dir: Path,
    name: str,
    tasks: List[str],
    description: str = "",
    force: bool = False
) -> Tuple[bool, Path]:
    """初始化自定义工作流
    
    Args:
        workflow_dir: 工作流目录路径
        name: 工作流名称
        tasks: 任务列表
        description: 工作流描述
        force: 是否强制覆盖已存在的文件
        
    Returns:
        Tuple[bool, Path]: (是否创建了新文件, 工作流文件路径)
    """
    ensure_workflow_directory(workflow_dir)
    
    workflow_path = workflow_dir / f"{name}.json"
    
    # 检查文件是否存在
    file_existed = workflow_path.exists()
    
    if file_existed and not force:
        return False, workflow_path
    
    # 创建自定义工作流配置
    workflow_config = _create_custom_workflow_template(name, tasks, description)
    
    with open(workflow_path, 'w', encoding='utf-8') as f:
        json.dump(workflow_config, f, indent=2, ensure_ascii=False)
    
    return True, workflow_path


def list_available_templates() -> List[str]:
    """列出所有可用的工作流模板"""
    return list(_get_workflow_templates().keys())


def list_available_tasks() -> List[str]:
    """列出所有可用的任务"""
    return [task["name"] for task in _get_available_tasks()]


def get_template_info(template_name: str) -> Optional[Dict[str, Any]]:
    """获取指定模板的详细信息"""
    templates = _get_workflow_templates()
    return templates.get(template_name)


def init_workflow(
    workflow_dir: Optional[Path] = None,
    template: Optional[str] = None,
    name: Optional[str] = None,
    tasks: Optional[List[str]] = None,
    description: str = "",
    force: bool = False
) -> Dict[str, Dict[str, Any]]:
    """初始化工作流文件
    
    Args:
        workflow_dir: 工作流目录，如果为 None 则使用配置目录中的 workflows 子目录
        template: 预定义模板名称
        name: 工作流名称
        tasks: 自定义任务列表
        description: 工作流描述
        force: 是否强制覆盖已存在的文件
        
    Returns:
        Dictionary mapping workflow names to their status and paths
        Format: {"workflow_name": {"created": bool, "path": Path}}
    """
    if workflow_dir is None:
        workflow_dir = ensure_workflow_directory()
    
    created_workflows = {}
    
    if template:
        # 使用预定义模板
        output_name = name or template
        was_created, workflow_path = init_workflow_template(
            workflow_dir, template, output_name, force
        )
        created_workflows[output_name] = {
            "created": was_created,
            "path": workflow_path,
            "type": "template"
        }
    elif name and tasks:
        # 创建自定义工作流
        was_created, workflow_path = init_custom_workflow(
            workflow_dir, name, tasks, description, force
        )
        created_workflows[name] = {
            "created": was_created,
            "path": workflow_path,
            "type": "custom"
        }
    else:
        raise ValueError("必须指定模板名称或者工作流名称和任务列表")
    
    return created_workflows


def get_workflow_status(base_path: Optional[Path] = None) -> Dict[str, bool]:
    """检查工作流目录和文件的存在状态
    
    Args:
        base_path: 基础目录路径（已弃用，保留兼容性）
        
    Returns:
        Dictionary mapping status type to existence status
    """
    from ..config.paths import get_config_directory
    
    config_dir = get_config_directory()
    workflow_dir = config_dir / "workflows"
    status = {
        'workflow_dir': workflow_dir.exists(),
        'workflows': {}
    }
    
    if workflow_dir.exists():
        # 检查现有的工作流文件
        for workflow_file in workflow_dir.glob("*.json"):
            status['workflows'][workflow_file.stem] = True
    
    return status