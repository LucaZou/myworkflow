from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass(slots=True)
class Settings:
    """Application-wide configuration loaded from environment variables.

    负责从环境变量加载全局配置，集中管理运行时所需的关键参数。
    """

    openai_api_key: Optional[str] = field(default=None)
    openai_model: str = field(default="gpt-4o-mini")
    default_workflow: Optional[str] = field(default=None)
    event_watch_paths: List[str] = field(default_factory=list)
    extra: Dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_env(cls) -> "Settings":
        watch_paths = os.getenv("MYWORKFLOW_WATCH_PATHS", "")
        return cls(
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            openai_model=os.getenv("MYWORKFLOW_OPENAI_MODEL", "gpt-4o-mini"),
            default_workflow=os.getenv("MYWORKFLOW_DEFAULT_WORKFLOW"),
            event_watch_paths=[p for p in watch_paths.split(":") if p],
            extra={k: v for k, v in os.environ.items() if k.startswith("MYWORKFLOW_")},
        )
