from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv


@dataclass(slots=True)
class Settings:
    """Application-wide configuration loaded from environment variables.

    负责从环境变量加载全局配置，集中管理运行时所需的关键参数。
    """

    llm_api_key: Optional[str] = field(default=None)
    llm_model: str = field(default="deepseek-chat")
    llm_base_url: str = field(default="https://api.deepseek.com/v1")
    default_workflow: Optional[str] = field(default=None)
    event_watch_paths: List[str] = field(default_factory=list)
    mcp_config_path: Optional[Path] = field(default=None)
    app_config_path: Optional[Path] = field(default=None)
    app_config: Dict[str, Any] = field(default_factory=dict)
    extra: Dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_env(cls) -> "Settings":
        # 加载 .env 配置文件，便于集中管理环境变量。
        load_dotenv()
        watch_paths = os.getenv("MYWORKFLOW_WATCH_PATHS", "")
        config_path = os.getenv("MYWORKFLOW_MCP_CONFIG")
        llm_api_key = (
            os.getenv("MYWORKFLOW_LLM_API_KEY")
            or os.getenv("DEEPSEEK_API_KEY")
            or os.getenv("OPENAI_API_KEY")
        )
        llm_model = os.getenv("MYWORKFLOW_LLM_MODEL", "deepseek-chat")
        llm_base_url = os.getenv("MYWORKFLOW_LLM_BASE_URL", "https://api.deepseek.com/v1")
        app_config_path = os.getenv("MYWORKFLOW_CONFIG_FILE")
        config_data: Dict[str, Any] = {}
        resolved_config_path: Optional[Path] = None
        if app_config_path:
            path = Path(app_config_path).expanduser()
            if path.exists():
                resolved_config_path = path
                try:
                    config_data = json.loads(path.read_text())
                except json.JSONDecodeError:
                    config_data = {}
        return cls(
            llm_api_key=llm_api_key,
            llm_model=llm_model,
            llm_base_url=llm_base_url,
            default_workflow=os.getenv("MYWORKFLOW_DEFAULT_WORKFLOW"),
            event_watch_paths=[p for p in watch_paths.split(":") if p],
            mcp_config_path=Path(config_path).expanduser() if config_path else None,
            app_config_path=resolved_config_path,
            app_config=config_data,
            extra={k: v for k, v in os.environ.items() if k.startswith("MYWORKFLOW_")},
        )
