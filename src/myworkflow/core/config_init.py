"""Configuration initialization module.

This module provides functionality to automatically generate default configuration files
during installation or first run, reducing configuration errors and improving user experience.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

from .config import Settings


def _get_default_task_configs() -> Dict[str, Any]:
    """动态获取任务的默认配置
    
    从已注册的任务中提取参数模型的默认值，生成配置模板
    """
    try:
        from .registry import global_task_registry
        from .task_spec import TaskParameters
        from pydantic import Field
        from pydantic.fields import FieldInfo
        
        # 尝试导入PydanticUndefined，如果失败则使用Ellipsis作为替代
        try:
            from pydantic._internal._utils import PydanticUndefined
        except ImportError:
            # 在较新版本的pydantic中，可能位置不同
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
            "workflow_directory": "./workflow",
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

DEFAULT_MCP_CONFIG = {
    "mcpServers": {
        "filesystem": {
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-filesystem", "."]
        }
    }
}

DEFAULT_ENV_CONTENT = """# MyWorkflow Configuration
# Copy this file to .env and update the values as needed

# LLM Configuration (Optional)
# MYWORKFLOW_LLM_API_KEY=sk-your-api-key-here
# MYWORKFLOW_LLM_MODEL=deepseek-chat
# MYWORKFLOW_LLM_BASE_URL=https://api.deepseek.com/v1

# MCP Configuration (Optional)
# MYWORKFLOW_MCP_CONFIG=./configs/mcp-config.json

# Application Configuration (Optional)
# MYWORKFLOW_CONFIG_FILE=./configs/app_config.json

# Event Watching (Optional)
# MYWORKFLOW_WATCH_PATHS=./src:./docs

# Default Workflow (Optional)
# MYWORKFLOW_DEFAULT_WORKFLOW=git_analysis_workflow
"""


def ensure_config_directory(base_path: Optional[Path] = None) -> Path:
    """Ensure the configs directory exists."""
    if base_path is None:
        base_path = Path.cwd()
    
    config_dir = base_path / "configs"
    config_dir.mkdir(exist_ok=True)
    return config_dir


def init_app_config(config_path: Optional[Path] = None, force: bool = False) -> Path:
    """Initialize app_config.json with default values.
    
    Args:
        config_path: Path to the config file. If None, uses ./configs/app_config.json
        force: If True, overwrites existing file
        
    Returns:
        Path to the created/existing config file
    """
    if config_path is None:
        config_dir = ensure_config_directory()
        config_path = config_dir / "app_config.json"
    
    if config_path.exists() and not force:
        return config_path
    
    # Ensure parent directory exists
    config_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Write default configuration (dynamically generated)
    default_config = _get_default_app_config()
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(default_config, f, indent=2, ensure_ascii=False)
    
    return config_path


def init_mcp_config(config_path: Optional[Path] = None, force: bool = False) -> Path:
    """Initialize mcp-config.json with default values.
    
    Args:
        config_path: Path to the config file. If None, uses ./configs/mcp-config.json
        force: If True, overwrites existing file
        
    Returns:
        Path to the created/existing config file
    """
    if config_path is None:
        config_dir = ensure_config_directory()
        config_path = config_dir / "mcp-config.json"
    
    if config_path.exists() and not force:
        return config_path
    
    # Ensure parent directory exists
    config_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Write default configuration
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(DEFAULT_MCP_CONFIG, f, indent=2, ensure_ascii=False)
    
    return config_path


def init_env_file(env_path: Optional[Path] = None, force: bool = False) -> Path:
    """Initialize .env file with default template.
    
    Args:
        env_path: Path to the .env file. If None, uses ./.env
        force: If True, overwrites existing file
        
    Returns:
        Path to the created/existing .env file
    """
    if env_path is None:
        env_path = Path.cwd() / ".env"
    
    if env_path.exists() and not force:
        return env_path
    
    # Write default .env template
    with open(env_path, 'w', encoding='utf-8') as f:
        f.write(DEFAULT_ENV_CONTENT)
    
    return env_path


def init_config(config_dir: Optional[Path] = None, force: bool = False) -> Dict[str, Path]:
    """Initialize configuration files.
    
    Args:
        config_dir: Directory to create config files in. If None, uses ./configs
        force: If True, overwrites existing files
        
    Returns:
        Dictionary mapping config names to their paths
    """
    if config_dir is None:
        config_dir = ensure_config_directory()
    
    created_configs = {}
    
    # Initialize app_config.json only
    app_config_path = init_app_config(config_dir / "app_config.json", force)
    created_configs["app_config"] = app_config_path
    
    return created_configs


def init_all_configs(base_path: Optional[Path] = None, force: bool = False) -> Dict[str, Path]:
    """Initialize all configuration files.
    
    Args:
        base_path: Base directory for configuration files
        force: If True, overwrites existing files
        
    Returns:
        Dictionary mapping config type to file path
    """
    if base_path is None:
        base_path = Path.cwd()
    
    results = {}
    
    # Initialize app config
    results['app_config'] = init_app_config(
        base_path / "configs" / "app_config.json", 
        force=force
    )
    
    # Initialize MCP config
    results['mcp_config'] = init_mcp_config(
        base_path / "configs" / "mcp-config.json", 
        force=force
    )
    
    # Initialize .env file
    results['env_file'] = init_env_file(
        base_path / ".env", 
        force=force
    )
    
    return results


def get_config_status(base_path: Optional[Path] = None) -> Dict[str, bool]:
    """Check which configuration files exist.
    
    Args:
        base_path: Base directory to check
        
    Returns:
        Dictionary mapping config type to existence status
    """
    if base_path is None:
        base_path = Path.cwd()
    
    return {
        'app_config': (base_path / "configs" / "app_config.json").exists(),
        'mcp_config': (base_path / "configs" / "mcp-config.json").exists(),
        'env_file': (base_path / ".env").exists(),
        'configs_dir': (base_path / "configs").exists(),
    }


def auto_init_missing_configs(base_path: Optional[Path] = None) -> Dict[str, Path]:
    """Automatically initialize any missing configuration files.
    
    This function is designed to be called during application startup
    to ensure all necessary configuration files exist.
    
    Args:
        base_path: Base directory for configuration files
        
    Returns:
        Dictionary of newly created config files
    """
    if base_path is None:
        base_path = Path.cwd()
    
    status = get_config_status(base_path)
    created = {}
    
    if not status['app_config']:
        created['app_config'] = init_app_config(base_path / "configs" / "app_config.json")
    
    if not status['mcp_config']:
        created['mcp_config'] = init_mcp_config(base_path / "configs" / "mcp-config.json")
    
    if not status['env_file']:
        created['env_file'] = init_env_file(base_path / ".env")
    
    return created