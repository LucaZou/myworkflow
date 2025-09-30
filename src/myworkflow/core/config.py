from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv

from .config_paths import get_app_config_path, get_mcp_config_path


@dataclass(slots=True)
class Settings:
    """Application-wide configuration loaded from environment variables.

    负责从环境变量加载全局配置，集中管理运行时所需的关键参数。
    """

    llm_api_key: Optional[str] = field(default=None)
    llm_model: str = field(default="deepseek-chat")
    llm_base_url: str = field(default="https://api.deepseek.com/v1")
    mcp_config_path: Optional[Path] = field(default=None)
    app_config_path: Optional[Path] = field(default=None)
    app_config: Dict[str, Any] = field(default_factory=dict)
    extra: Dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_env(cls) -> Settings:
        """从环境变量创建配置"""
        load_dotenv()
        
        # 获取LLM配置
        llm_api_key = os.getenv("MYWORKFLOW_LLM_API_KEY")
        llm_model = os.getenv("MYWORKFLOW_LLM_MODEL", "deepseek-chat")
        llm_base_url = os.getenv("MYWORKFLOW_LLM_BASE_URL", "https://api.deepseek.com/v1")
        
        # 使用新的配置路径查找逻辑
        app_config_path = get_app_config_path()
        mcp_config_path = get_mcp_config_path()
        
        # 加载应用配置
        config_data: Dict[str, Any] = {}
        if app_config_path and app_config_path.exists():
            try:
                config_data = json.loads(app_config_path.read_text())
            except json.JSONDecodeError:
                config_data = {}
        
        return cls(
            llm_api_key=llm_api_key,
            llm_model=llm_model,
            llm_base_url=llm_base_url,
            mcp_config_path=mcp_config_path,
            app_config_path=app_config_path,
            app_config=config_data,
            extra={k: v for k, v in os.environ.items() if k.startswith("MYWORKFLOW_")},
        )
