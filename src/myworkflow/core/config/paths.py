"""配置路径管理模块

提供统一的配置路径查找逻辑，支持两级查找优先级：
1. 项目本地配置 (.myworkflow/)
2. 用户全局配置 (~/.myworkflow/)
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional


def get_config_directory() -> Path:
    """获取配置目录路径
    
    查找优先级：
    1. ./.myworkflow/
    2. ~/.myworkflow/
    
    Returns:
        Path: 配置目录路径
    """
    # 1. 项目本地配置
    local_config = Path(".myworkflow")
    if local_config.exists():
        return local_config
    
    # 2. 用户全局配置
    user_config = Path.home() / ".myworkflow"
    if user_config.exists():
        return user_config
    
    # 3. 默认使用本地配置目录
    return local_config


def get_workflow_directory() -> Path:
    """获取工作流目录路径
    
    查找优先级：
    1. ./.myworkflow/workflows/
    2. ~/.myworkflow/workflows/
    
    Returns:
        Path: 工作流目录路径
    """
    # 1. 项目本地配置
    local_workflows = Path(".myworkflow") / "workflows"
    if local_workflows.exists():
        return local_workflows
    
    # 2. 用户全局配置
    user_workflows = Path.home() / ".myworkflow" / "workflows"
    if user_workflows.exists():
        return user_workflows
    
    # 3. 默认使用本地工作流目录
    return local_workflows


def get_app_config_path() -> Optional[Path]:
    """获取应用配置文件路径
    
    查找优先级：
    1. 环境变量 MYWORKFLOW_CONFIG_FILE
    2. ./.myworkflow/app_config.json
    3. ~/.myworkflow/app_config.json
    
    Returns:
        Optional[Path]: 配置文件路径，如果不存在则返回None
    """
    # 1. 环境变量指定的路径
    env_path = os.getenv("MYWORKFLOW_CONFIG_FILE")
    if env_path:
        path = Path(env_path).expanduser()
        if path.exists():
            return path
    
    # 2. 项目本地配置
    local_config = Path(".myworkflow") / "app_config.json"
    if local_config.exists():
        return local_config
    
    # 3. 用户全局配置
    user_config = Path.home() / ".myworkflow" / "app_config.json"
    if user_config.exists():
        return user_config
    
    return None


def get_mcp_config_path() -> Optional[Path]:
    """获取MCP配置文件路径
    
    查找优先级：
    1. 环境变量 MYWORKFLOW_MCP_CONFIG
    2. ./.myworkflow/mcp_config.json
    3. ~/.myworkflow/mcp_config.json
    
    Returns:
        Optional[Path]: MCP配置文件路径，如果不存在则返回None
    """
    # 1. 环境变量指定的路径
    env_path = os.getenv("MYWORKFLOW_MCP_CONFIG")
    if env_path:
        path = Path(env_path).expanduser()
        if path.exists():
            return path
    
    # 2. 项目本地配置
    local_config = Path(".myworkflow") / "mcp_config.json"
    if local_config.exists():
        return local_config
    
    # 3. 用户全局配置
    user_config = Path.home() / ".myworkflow" / "mcp_config.json"
    if user_config.exists():
        return user_config
    
    return None


def get_default_app_config_path() -> Path:
    """获取默认应用配置文件路径（用于创建新配置）
    
    Returns:
        Path: 默认配置文件路径
    """
    return get_config_directory() / "app_config.json"


def get_default_mcp_config_path() -> Path:
    """获取默认MCP配置文件路径（用于创建新配置）
    
    Returns:
        Path: 默认MCP配置文件路径
    """
    return get_config_directory() / "mcp_config.json"


def ensure_config_directory() -> Path:
    """确保配置目录存在
    
    Returns:
        Path: 配置目录路径
    """
    config_dir = get_config_directory()
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


def ensure_workflow_directory() -> Path:
    """确保工作流目录存在
    
    Returns:
        Path: 工作流目录路径
    """
    workflow_dir = get_workflow_directory()
    workflow_dir.mkdir(parents=True, exist_ok=True)
    return workflow_dir