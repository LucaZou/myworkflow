"""Configuration initialization module.

This module provides functionality to automatically generate default configuration files
during installation or first run, reducing configuration errors and improving user experience.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple


def _get_default_task_configs() -> Dict[str, Any]:
    """动态获取任务的默认配置
    
    从已注册的任务中提取参数模型的默认值，生成配置模板
    """
    try:
        from .registry import global_task_registry
        
        # 尝试导入PydanticUndefined，如果失败则使用Ellipsis作为替代
        try:
            from pydantic._internal._utils import PydanticUndefined
        except ImportError:
            try:
                from pydantic.fields import PydanticUndefined
            except ImportError:
                # 如果都导入失败，使用Ellipsis作为未定义值
                PydanticUndefined = ...
        
        task_configs = {}
        
        # 遍历所有已注册的任务
        for task_spec in global_task_registry.tasks():
            # 检查任务是否有参数模型
            if not hasattr(task_spec, 'ParametersModel') or not task_spec.ParametersModel:
                continue
                
            # 跳过基础任务，只为专业化任务生成配置
            if task_spec.name in ['echo', 'shell', 'write_file', 'read_file', 'copy_file', 
                                'move_path', 'ensure_directory', 'git_command', 'http_request',
                                'download_file', 'check_url', 'json_process', 'csv_process',
                                'text_process', 'env_var', 'process_mgmt', 'system_info',
                                'service_mgmt', 'desktop_notification']:
                continue
            
            try:
                # 获取参数模型的字段信息
                fields = task_spec.ParametersModel.model_fields
                task_config = {}
                
                for field_name, field_info in fields.items():
                    # 获取字段的默认值
                    if (field_info.default is not None and 
                        field_info.default is not PydanticUndefined and 
                        field_info.default != ...):
                        # 处理路径类型
                        if hasattr(field_info.default, '__fspath__'):
                            task_config[field_name] = str(field_info.default)
                        # 处理枚举类型
                        elif hasattr(field_info.default, 'value'):
                            task_config[field_name] = field_info.default.value
                        else:
                            task_config[field_name] = field_info.default
                    elif field_info.default_factory is not None:
                        # 处理工厂函数默认值
                        try:
                            default_value = field_info.default_factory()
                            task_config[field_name] = default_value
                        except:
                            pass
                    else:
                        # 为必需字段提供合理的默认值
                        annotation = field_info.annotation
                        if annotation == str:
                            if 'path' in field_name.lower() or 'directory' in field_name.lower():
                                task_config[field_name] = "."
                            elif 'url' in field_name.lower():
                                task_config[field_name] = "https://example.com"
                            else:
                                task_config[field_name] = ""
                        elif annotation == int:
                            task_config[field_name] = 0
                        elif annotation == bool:
                            task_config[field_name] = False
                
                # 只有当任务有配置项时才添加
                if task_config:
                    task_configs[task_spec.name] = task_config
                    
            except Exception as e:
                # 如果某个任务的配置生成失败，跳过它
                continue
                
        return task_configs
        
    except ImportError as e:
        # 如果无法导入注册表，返回空配置
        return {}


def _get_default_app_config() -> Dict[str, Any]:
    """获取默认应用配置"""
    return {
        "tasks": _get_default_task_configs(),
        "global": {
            "default_timeout": 300,
            "max_parallel_tasks": 5,
            "workflow_directory": "./.myworkflow/workflows",
            "log_level": "INFO"
        },
        "integrations": {
            "llm": {
                "fallback_to_rules": True,
                "cache_predictions": True,
                "max_retries": 3
            },
            "mcp": {
                "enabled": True,
                "timeout": 30
            }
        }
    }


def ensure_config_directory(base_path: Optional[Path] = None) -> Path:
    """Ensure the configs directory exists."""
    from .config_paths import ensure_config_directory as ensure_new_config_directory
    
    # 使用新的配置路径逻辑
    return ensure_new_config_directory()


def init_app_config(config_dir: Path, force: bool = False) -> Tuple[bool, Path]:
    """初始化应用配置文件。
    
    Args:
        config_dir: 配置目录路径
        force: 是否强制覆盖已存在的文件
        
    Returns:
        Tuple[bool, Path]: (是否创建了新文件, 配置文件路径)
    """
    from .config_paths import get_default_app_config_path
    
    # 使用新的配置路径逻辑
    config_path = get_default_app_config_path()
    
    # 确保配置目录存在
    config_path.parent.mkdir(parents=True, exist_ok=True)
    
    # 检查文件是否存在
    file_existed = config_path.exists()
    
    if file_existed and not force:
        return False, config_path
    
    # 获取默认配置并写入文件
    default_config = _get_default_app_config()
    
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(default_config, f, indent=2, ensure_ascii=False)
    
    return True, config_path


def init_config(config_dir: Optional[Path] = None, force: bool = False) -> Dict[str, Dict[str, Any]]:
    """Initialize configuration files.
    
    Args:
        config_dir: Directory to create config files in. If None, uses ./configs
        force: If True, overwrites existing files
        
    Returns:
        Dictionary mapping config names to their status and paths
        Format: {"config_name": {"created": bool, "path": Path}}
    """
    if config_dir is None:
        config_dir = ensure_config_directory()
    
    created_configs = {}
    
    # Initialize app_config.json only
    was_created, app_config_path = init_app_config(config_dir, force)
    created_configs["app_config"] = {
        "created": was_created,
        "path": app_config_path
    }
    
    return created_configs


def get_config_status(base_path: Optional[Path] = None) -> Dict[str, bool]:
    """Check which configuration files exist.
    
    Args:
        base_path: Base directory to check
        
    Returns:
        Dictionary mapping config type to existence status
    """
    from .config_paths import get_app_config_path, get_mcp_config_path, get_config_directory
    
    if base_path is None:
        base_path = Path.cwd()
    
    return {
        'app_config': get_app_config_path() is not None,
        'mcp_config': get_mcp_config_path() is not None,
        'env_file': (base_path / ".env").exists(),
        'configs_dir': get_config_directory().exists(),
    }